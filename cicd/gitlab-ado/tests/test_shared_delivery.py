import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml


class SharedDeliveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / 'ado'
        shutil.copytree(Path(__file__).resolve().parents[1] / 'ado', self.root,
                        ignore=shutil.ignore_patterns('dist', '__pycache__'))
        self.dist = self.root / 'dist'
        self.config = self.root / 'configs/nonprod/project-a.yml'
        self.entry = Path('pipelines/project-a/file-delivery.yml')

    def generate(self, *args, success=True):
        result = subprocess.run([sys.executable, 'tools/build_entries.py', *args], cwd=self.root,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, success, result.stderr)

    def test_both_profiles(self):
        self.generate('--check', success=False)
        self.assertFalse(self.dist.exists())
        self.generate()
        self.generate('--check')
        shared = {}
        for profile in ('nonprod', 'prod'):
            folder = self.dist / profile
            data = json.loads((folder / 'release.json').read_bytes())
            self.assertEqual(data['profile'], profile)
            shared[profile] = {k: v for k, v in data['sha256'].items() if not k.startswith(('configs/', 'pipelines/'))}
            self.assertEqual(len(shared[profile]), 12)
            self.assertIn('scripts/New-WindowsServicesHtmlReport.ps1', shared[profile])
            self.assertIn('templates/windows-services-report.yml', shared[profile])
            service = yaml.safe_load((folder / 'azure-pipelines-windows-services.yml').read_bytes())
            steps = service['jobs'][0]['strategy']['rolling']['deploy']['steps']
            template = yaml.safe_load((folder / steps[-1]['template']).read_bytes())
            self.assertEqual(set(steps[-1]['parameters']) | {'servicePlan'}, {p['name'] for p in template['parameters']})
            report_template = yaml.safe_load((folder / 'templates/windows-services-report.yml').read_bytes())
            self.assertEqual(report_template['jobs'][0]['dependsOn'], 'WindowsServices')
            self.assertEqual(report_template['jobs'][0]['condition'], 'always()')
            report_steps = report_template['jobs'][0]['steps']
            self.assertEqual(report_steps[0]['template'], 'select-checkout-git.yml')
            self.assertEqual(report_steps[1]['checkout'], 'self')
            self.assertEqual(report_steps[2]['inputs']['itemPattern'], '**/service-report.json')
            self.assertTrue(report_steps[2]['continueOnError'])
            self.assertIn('azure-pipelines-windows-services.yml', shared[profile])
            entry = yaml.safe_load((folder / self.entry).read_bytes())
            fields = {p['name']: p for p in entry['parameters']}
            stage = entry['stages'][0]
            template = (folder / self.entry.parent / stage['template']).resolve()
            self.assertEqual(template, folder / 'templates/manual-file-delivery.yml')
            expected = yaml.safe_load(template.read_bytes())['parameters']
            params = stage['parameters']
            supplied = {k for k in params if not k.startswith('${{')}
            self.assertEqual(supplied | {'sourceRef'}, {p['name'] for p in expected})
            config = yaml.safe_load((self.root / 'configs' / profile / 'project-a.yml').read_bytes())
            names = [name for group in config['environments'].values() for name in group]
            self.assertEqual(fields['environmentName']['values'], names)
            self.assertEqual(params['agentName'], config['agentName'])
            self.assertEqual(fields['sourcePath']['default'], '.')
            self.assertIn('整個 Repo', fields['sourcePath']['displayName'])
            self.assertNotIn('gitlabBranch', fields)
            if profile == 'prod':
                self.assertEqual(params['sourceRef'], 'refs/heads/production')
            else:
                self.assertNotIn('sourceRef', params)
                for group, branch in [('sit', 'main'), ('uat', 'pre-production')]:
                    for name in config['environments'][group]:
                        key = "${{ if eq(parameters.environmentName, '" + name + "') }}"
                        self.assertEqual(params[key], {'sourceRef': 'refs/heads/' + branch})
        self.assertEqual(shared['prod'], shared['nonprod'])

    def test_package_git_check_before_checkout(self):
        self.generate()
        for profile in ('nonprod', 'prod'):
            folder = self.dist / profile / 'templates'
            for name in ('manual-file-delivery.yml', 'system-delivery.yml'):
                package = yaml.safe_load((folder / name).read_bytes())['stages'][0]
                job = package['jobs'][-1]
                if 'job' not in job:
                    job = next(iter(job.values()))[0]
                self.assertEqual(job['steps'][0], {'template': 'select-checkout-git.yml'})
                self.assertEqual(job['steps'][1]['checkout'], 'self')
                self.assertIn({'name': 'System.PreferGitFromPath', 'value': 'true'}, job['variables'])
                probe = yaml.safe_load((folder / job['steps'][0]['template']).read_bytes())['steps'][0]
                self.assertEqual(probe['inputs']['workingDirectory'], '$(Agent.TempDirectory)')
                self.assertIn('##vso[task.prependpath]', probe['inputs']['script'])

    def test_joint_selection(self):
        self.generate()
        system_file = self.dist / 'nonprod/pipelines/system-b/system-delivery.yml'
        system = yaml.safe_load(system_file.read_text(encoding='utf8'))
        fields = {p['name']: p for p in system['parameters']}
        self.assertEqual([name for name in fields if name.startswith('include_')], ['include_B_Web', 'include_B_API', 'include_B_Batch'])
        self.assertTrue(all(fields[name]['default'] is False for name in ('include_B_Web', 'include_B_API', 'include_B_Batch')))
        for repo in ('B_Web', 'B_API', 'B_Batch'):
            self.assertEqual(fields[f'sourcePath_{repo}']['default'], '.')
        args = system['stages'][0]['parameters']
        self.assertEqual(len(args['repositories']), 3)
        enabled = {'B_Web', 'B_API'}
        selected = []
        for option in args['repositories']:
            for key in enabled:
                selected.extend(option.get('${{ if eq(parameters.include_' + key + ', true) }}', []))
        self.assertEqual([r['artifact'] for r in selected], ['selected-files-B_Web', 'selected-files-B_API'])
        self.assertEqual([r['variableGroup'] for r in selected], ['GitLab-B-Web', 'GitLab-B-API'])
        sit = "${{ if eq(parameters.environmentName, 'System-B-SIT-DC1') }}"
        self.assertEqual([r[sit]['sourceRef'] for r in selected], ['refs/heads/main', 'refs/heads/master'])
        prod = yaml.safe_load((self.dist / 'prod/pipelines/system-b/system-delivery.yml').read_bytes())
        for option in prod['stages'][0]['parameters']['repositories']:
            self.assertEqual(next(iter(option.values()))[0]['sourceRef'], 'refs/heads/production')
        template = yaml.safe_load((self.dist / 'nonprod/templates/system-delivery.yml').read_text(encoding='utf8'))
        package, deliver = template['stages']
        self.assertEqual(set(args), {p['name'] for p in template['parameters']})
        self.assertIn('${{ if eq(length(parameters.repositories), 0) }}', package['jobs'][0])
        self.assertEqual((deliver['dependsOn'], deliver['condition']), ('Package', 'succeeded()'))
        package_job = package['jobs'][1]
        self.assertIn('${{ each repo in parameters.repositories }}', package_job)
        delivery = template['stages'][1]['jobs'][0]
        self.assertEqual(delivery['strategy']['rolling']['maxParallel'], '${{ parameters.maxParallel }}')
        self.assertIn('${{ each repo in parameters.repositories }}', delivery['strategy']['rolling']['deploy']['steps'][-1])
        for name in ('B-Web', 'B-API', 'B-Batch'):
            single = self.dist / 'nonprod/pipelines/system-b' / name / 'file-delivery.yml'
            self.assertTrue(single.exists())

    def test_selective_update_and_retirement(self):
        second = self.config.with_name('project-b.yml')
        config = yaml.safe_load(self.config.read_bytes())
        config.update(variableGroup='GitLab-B', sitBranch='master', environments={'sit': ['B-SIT']})
        second.write_text(yaml.safe_dump(config), encoding='utf8')
        self.generate('--profile', 'nonprod')
        self.assertFalse((self.dist / 'prod').exists())
        entry = self.dist / 'nonprod/pipelines/project-b/file-delivery.yml'
        self.assertEqual(yaml.safe_load(entry.read_bytes())['stages'][0]['parameters']['variableGroup'], 'GitLab-B')
        self.assertEqual(yaml.safe_load(entry.read_bytes())['stages'][0]['parameters']['sourceRef'], 'refs/heads/master')
        second.unlink()
        self.generate('--profile', 'nonprod', '--check', success=False)
        self.generate()
        self.assertFalse(entry.exists())
        unknown = self.dist / 'prod/manual.yml'
        unknown.write_bytes(b'# manual')
        self.generate(success=False)
        self.assertEqual(unknown.read_bytes(), b'# manual')
        self.generate('--profile', 'nonprod')

    def test_invalid_nonprod_mapping(self):
        original = yaml.safe_load(self.config.read_bytes())
        for override in [{'sitBranch': 'develop'}, {'environments': {'sit': ['DC1'], 'uat': ['dc1']}},
                         {'environments': {'prod': ['PROD']}}]:
            self.config.write_text(yaml.safe_dump({**original, **override}), encoding='utf8')
            self.generate(success=False)
            self.assertFalse(self.dist.exists())

    def test_system_delivery_config_rejects_collisions_and_bad_names(self):
        path = self.root / 'configs/nonprod/system-b.yml'
        config = yaml.safe_load(path.read_bytes())
        config['repositories'][1]['destinations'] = config['repositories'][0]['destinations']
        path.write_text(yaml.safe_dump(config), encoding='utf8')
        self.generate(success=False)
        self.assertFalse(self.dist.exists())
        config['repositories'][1]['destinations'] = [r'D:\Delivery\System-B\API']
        config['repositories'][0]['name'] = 'bad/name'
        path.write_text(yaml.safe_dump(config), encoding='utf8')
        self.generate(success=False)
        self.assertFalse(self.dist.exists())

    def test_http_requires_per_repo_opt_in(self):
        for profile in ('prod', 'nonprod'):
            folder = self.root / 'configs' / profile
            for filename in ('project-a.yml', 'system-b.yml'):
                path = folder / filename
                config = yaml.safe_load(path.read_bytes())
                repo = config['repositories'][0] if 'repositories' in config else config
                repo.update(repositoryUrl='http://gitlab.invalid:8080/team/app.git', allowInsecureHttp=True)
                path.write_text(yaml.safe_dump(config), encoding='utf8')
        self.generate()
        for profile in ('prod', 'nonprod'):
            folder = self.dist / profile / 'pipelines'
            for entry in (self.entry.relative_to('pipelines'), 'system-b/B-Web/file-delivery.yml'):
                params = yaml.safe_load((folder / entry).read_bytes())['stages'][0]['parameters']
                self.assertIs(params['allowInsecureHttp'], True)
            joint = yaml.safe_load((folder / 'system-b/system-delivery.yml').read_bytes())
            repos = joint['stages'][0]['parameters']['repositories']
            self.assertEqual([next(iter(r.values()))[0]['allowInsecureHttp'] for r in repos], [True, False, False])
        config = yaml.safe_load(self.config.read_bytes())
        for flag in (None, False, 'true', True):
            if flag is None:
                config.pop('allowInsecureHttp')
            else:
                config['allowInsecureHttp'] = flag
            if flag is True:
                config['repositoryUrl'] = 'http://user@gitlab.invalid/team/app.git'
            self.config.write_text(yaml.safe_dump(config), encoding='utf8')
            self.generate(success=False)

    def test_service_entries(self):
        self.generate()
        for profile in ('nonprod', 'prod'):
            for system in ('project-a', 'system-b'):
                folder = self.dist / profile
                path = folder / 'pipelines' / system / 'windows-services.yml'
                entry = yaml.safe_load(path.read_bytes())
                fields = {p['name']: p for p in entry['parameters']}
                self.assertNotIn('serviceNames', path.read_text(encoding='utf8'))
                config = yaml.safe_load((folder / 'configs' / (system + '.yml')).read_bytes())
                settings = config['windowsServices']
                step = entry['jobs'][0]['strategy']['rolling']['deploy']['steps'][-1]
                self.assertEqual((path.parent / step['template']).resolve(), folder / 'templates/windows-services.yml')
                envs = [name for group in config['environments'].values() for name in group]
                self.assertEqual(fields['environmentName']['values'], envs)
                for name in envs:
                    key = "${{ if eq(parameters.environmentName, '" + name + "') }}"
                    plan = json.loads(step['parameters'][key]['servicePlan'])
                    self.assertEqual(plan['environment'], name)
                    group = settings if isinstance(settings, list) else settings[name]
                    if isinstance(group, list):
                        self.assertEqual(plan['default'], ','.join(group))
                    else:
                        self.assertEqual(plan['default'], ','.join(group.get('default', [])) or None)
                        self.assertEqual(plan['vms'], {k: ','.join(v) for k, v in group['vms'].items()})

    @unittest.skipUnless(shutil.which('powershell'), 'Requires Windows PowerShell')
    def test_vm_service_selection(self):
        import base64
        import os
        self.generate()
        for profile, index, vm, expected in [
                ('nonprod', 0, 'b-worker01', 'SystemB-Core,SystemB-Worker'),
                ('nonprod', 0, 'OTHER', 'SystemB-Core,SystemB-API'),
                ('prod', 0, 'OTHER', None),
                ('prod', 0, 'B-AP01', 'SystemB-Core,SystemB-API'),
                ('nonprod', 1, 'DC2', 'SystemB-Core,SystemB-API')]:
            folder = self.dist / profile
            entry = yaml.safe_load((folder / 'pipelines/system-b/windows-services.yml').read_bytes())
            params = entry['jobs'][0]['strategy']['rolling']['deploy']['steps'][-1]['parameters']
            plan = [v['servicePlan'] for v in params.values() if isinstance(v, dict)][index]
            step = yaml.safe_load((folder / 'templates/windows-services.yml').read_bytes())['steps'][0]
            script = step['inputs']['script'].split('try {')[0] + 'Write-Output $names'
            env = dict(os.environ, **step['env'])
            env.update(ENVIRONMENT_NAME=json.loads(plan)['environment'],
                       ENVIRONMENT_RESOURCENAME=vm, SERVICE_PLAN=plan, AGENT_TEMPDIRECTORY=str(folder))
            result = subprocess.run(['powershell', '-NoProfile', '-OutputFormat', 'Text', '-EncodedCommand',
                                     base64.b64encode(script.encode('utf-16-le')).decode()], env=env, capture_output=True)
            if expected:
                self.assertEqual(result.returncode, 0, result.stderr.decode(errors='replace'))
                self.assertEqual(result.stdout.decode().splitlines()[-1], expected)
            else:
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('未設定服務清單', result.stderr.decode(errors='replace'))

    @unittest.skipUnless(shutil.which('powershell'), 'Requires Windows PowerShell')
    def test_service_task_without_utf8_bom(self):
        import os
        self.generate()
        folder = self.dist / 'nonprod'
        step = yaml.safe_load((folder / 'templates/windows-services.yml').read_bytes())['steps'][0]
        script = folder / 'scripts/Invoke-WindowsServices.ps1'
        script.write_bytes(script.read_text(encoding='utf-8-sig').encode('utf8'))
        task = folder / 'task.ps1'
        task.write_bytes(step['inputs']['script'].encode('ascii'))
        env = dict(os.environ, **step['env'])
        env.update(AGENT_TEMPDIRECTORY=str(folder), SERVICE_NAMES='RpcSs', SERVICE_MODE='僅檢查服務狀態',
                   SERVICE_PLAN='-', SERVICE_CONFIRMED='False', SERVICE_MISSING='視為失敗',
                   SERVICE_TIMEOUT='60', SERVICE_STABLE='0')
        result = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(task)],
                                cwd=folder, env=env, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors='replace'))
        report = json.loads(next(folder.glob('*/service-report.json')).read_bytes())
        self.assertEqual((report['Metadata']['Mode'], report['Services'][0]['Result']), ('僅檢查服務狀態', 'Passed'))

    @unittest.skipUnless(shutil.which('powershell'), 'Requires Windows PowerShell')
    def test_html_report_aggregates_vm_reports(self):
        import os
        self.generate()
        folder = self.dist / 'nonprod'
        input_dir = folder / 'windows-services-input'
        output_dir = folder / 'artifact-staging/windows-services-report'
        input_dir.mkdir()
        reports = [
            {'SchemaVersion': 1, 'Metadata': {'HostName': 'AP01', 'ResourceName': 'VM01', 'EnvironmentName': 'SIT-DC1', 'Run': '42', 'Mode': '僅檢查服務狀態', 'DurationSeconds': 1.2}, 'Services': [
                {'Order': 1, 'Name': 'Core', 'Initial': 'Running', 'Target': 'Running', 'Final': 'Running', 'Actions': '', 'DurationSeconds': 0, 'Result': 'Passed', 'Detail': '', 'Recovery': ''}]},
            {'SchemaVersion': 1, 'Metadata': {'HostName': 'AP02', 'ResourceName': 'VM02', 'EnvironmentName': 'SIT-DC1', 'Run': '42', 'Mode': '僅檢查服務狀態', 'DurationSeconds': 2.4}, 'Services': [
                {'Order': 1, 'Name': 'Core', 'Initial': 'Running', 'Target': 'Running', 'Final': 'Stopped', 'Actions': '', 'DurationSeconds': 0, 'Result': 'Failed', 'Detail': '<img src=x onerror=alert(1)>', 'Recovery': '請核對原始狀態 Running'}]}
        ]
        for index, report in enumerate(reports, 1):
            artifact = input_dir / f'services-VM0{index}'
            artifact.mkdir()
            (artifact / 'service-report.json').write_text(json.dumps(report, ensure_ascii=False), encoding='utf-8-sig')
        template = yaml.safe_load((folder / 'templates/windows-services-report.yml').read_bytes())
        inline = template['jobs'][0]['steps'][-1]['inputs']['script']
        task_script = folder / 'report-task.ps1'
        task_script.write_bytes(inline.encode('ascii'))
        env = dict(os.environ, BUILD_BUILDID='42', REPORT_DEPLOYMENT_RESULT='Succeeded', BUILD_SOURCESDIRECTORY=str(folder), BUILD_ARTIFACTSTAGINGDIRECTORY=str(folder / 'artifact-staging'),
                   PIPELINE_WORKSPACE=str(folder), AGENT_TEMPDIRECTORY=str(folder), REPORT_ENVIRONMENT='SIT-DC1',
                   REPORT_TARGET_MODE='環境內全部 VM', REPORT_VM_NAME='-', REPORT_TAGS='-',
                   REPORT_OPERATION='僅檢查服務狀態', REPORT_RUN_ID='42', REPORT_REQUESTED_BY='Revision Tester')
        result = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(task_script)],
                                cwd=folder, env=env, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors='replace'))
        summary = json.loads((output_dir / 'summary.json').read_text(encoding='utf-8-sig'))
        self.assertEqual((summary['summary']['status'], summary['summary']['vmTotal'], summary['summary']['servicesFailed']), ('FAIL', 2, 1))
        html = (output_dir / 'index.html').read_text(encoding='utf-8-sig')
        self.assertIn('VM01', html)
        self.assertIn('VM 失敗', html)
        self.assertIn('\\u003cimg src=x onerror=alert(1)\\u003e', html)
        self.assertNotIn('<img src=x onerror=alert(1)>', html)
        self.assertTrue((output_dir / 'summary.csv').exists())
        self.assertIn('##vso[artifact.upload containerfolder=windows-services-report;artifactname=windows-services-report;]',
                      result.stdout.decode('utf-8', errors='replace'))
        reports[1]['Services'][0].update(Result='Passed', Final='Running', Detail='')
        second_report = input_dir / 'services-VM02/service-report.json'
        second_report.write_text(json.dumps(reports[1], ensure_ascii=False), encoding='utf-8-sig')
        rerun = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(task_script)],
                               cwd=folder, env=env, capture_output=True)
        self.assertEqual(rerun.returncode, 0, rerun.stderr.decode(errors='replace'))
        complete = json.loads((output_dir / 'summary.json').read_text(encoding='utf-8-sig'))
        self.assertIsNone(complete['summary']['vmMissing'])
        self.assertEqual(complete['summary']['status'], 'UNVERIFIED')
        self.assertEqual(complete['context']['requestedBy'], 'Revision Tester')
        self.assertIn('UNVERIFIED', complete['context']['collectionNote'])

    @unittest.skipUnless(shutil.which('powershell'), 'Requires Windows PowerShell')
    def test_html_report_marks_missing_vm(self):
        self.generate()
        folder = self.dist / 'nonprod'
        input_dir = folder / 'empty-report-input'
        output_dir = folder / 'missing-report-output'
        input_dir.mkdir()
        script = folder / 'scripts/New-WindowsServicesHtmlReport.ps1'
        result = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script),
                                 '-InputDirectory', str(input_dir), '-OutputDirectory', str(output_dir),
                                 '-EnvironmentName', 'SIT-DC1', '-TargetMode', '指定單台 VM',
                                 '-RequestedVm', 'SIT-VM-01', '-Operation', '僅檢查服務狀態', '-RunId', '43'],
                                cwd=folder, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors='replace'))
        summary = json.loads((output_dir / 'summary.json').read_text(encoding='utf-8-sig'))
        self.assertEqual((summary['summary']['status'], summary['summary']['vmTotal'], summary['summary']['vmMissing']), ('MISSING', 1, 1))
        self.assertIn('SIT-VM-01', (output_dir / 'index.html').read_text(encoding='utf-8-sig'))
        self.assertEqual((output_dir / 'summary.csv').read_text(encoding='utf-8-sig').splitlines()[0],
                         '"ResourceName","HostName","Status","Services","Passed","Failed","Skipped","Aborted","DurationSeconds","SourceReport"')

    def test_optional_service_settings(self):
        config = yaml.safe_load(self.config.read_bytes())
        config.pop('windowsServices')
        self.config.write_text(yaml.safe_dump(config), encoding='utf8')
        self.generate()
        self.assertFalse((self.dist / 'nonprod/pipelines/project-a/windows-services.yml').exists())
        for bad in ([], ['A','a'], ['*'], ['$(secret)'], {'unknown': ['A']},
                    {'Project-A-SIT-DC1': {'vms': {'VM1': []}}}):
            config['windowsServices'] = bad
            self.config.write_text(yaml.safe_dump(config), encoding='utf8')
            self.generate(success=False)

    def test_bad_prod_config_stops_both(self):
        config = self.root / 'configs/prod/project-a.yml'
        original = yaml.safe_load(config.read_bytes())
        for key, value in [('environments', []), ('destinations', [r'..\B']), ('environments', {'sit': ['SIT']}),
                           ('variableGroup', '$(group)'), ('repositoryUrl', 'https://user@gitlab.example/b.git')]:
            config.write_text(yaml.safe_dump({**original, key: value}), encoding='utf8')
            self.generate(success=False)
            self.assertFalse(self.dist.exists())


if __name__ == '__main__':
    unittest.main()
