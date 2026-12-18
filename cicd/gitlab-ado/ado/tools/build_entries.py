"""Build standalone Azure Repos folders for the two ADO servers. Requires PyYAML."""
import argparse
import hashlib
import json
import tempfile
from pathlib import Path, PureWindowsPath
import re
from urllib.parse import urlsplit

import yaml

ROOT = Path(__file__).resolve().parents[1]
BASE = 'azure-pipelines-manual-file-delivery.yml'
BINDINGS = ('repositoryUrl', 'variableGroup', 'poolName', 'agentName')
CHOICES = {'environmentName': 'environments', 'destination': 'destinations'}
PROFILES = ('nonprod', 'prod')
SHARED = ('azure-pipelines-azagent-smoke.yml', 'azure-pipelines-windows-services.yml',
          'templates/manual-file-delivery.yml',
          'templates/system-delivery.yml', 'templates/select-checkout-git.yml',
          'scripts/Get-GitLabSource.ps1', 'scripts/New-GitLabSourcePackage.ps1',
          'templates/windows-services.yml', 'templates/windows-services-report.yml',
          'scripts/Invoke-WindowsServices.ps1', 'scripts/New-WindowsServicesHtmlReport.ps1',
          'scripts/Copy-GitLabSourcePackage.ps1')


def literal(value):
    return (isinstance(value, str) and bool(value.strip()) and value == value.strip()
            and not any(part in value for part in ('${{', '$(', '$[', '\n', '\r')))


def environment_refs(config, profile):
    groups = config['environments']
    branches = {'prod': 'production'}
    if profile == 'nonprod':
        if config['sitBranch'] not in ('main', 'master'):
            raise ValueError('sitBranch must be main or master')
        branches = {'sit': config['sitBranch'], 'uat': 'pre-production'}
    if not isinstance(groups, dict) or not groups or not groups.keys() <= branches.keys():
        raise ValueError(f'Invalid environment groups for {profile}')
    refs = {}
    seen = set()
    for group, branch in branches.items():
        names = groups.get(group, [])
        if not isinstance(names, list) or not all(map(literal, names)):
            raise ValueError(f'{group} must contain literal environment names')
        for name in names:
            if name.casefold() in seen:
                raise ValueError(f'Duplicate environment: {name}')
            seen.add(name.casefold())
            refs[name] = 'refs/heads/' + branch
    if not refs:
        raise ValueError('Configure at least one environment')
    return refs


def render(root, config, profile, nested=False):
    keys = {*BINDINGS, 'environments', 'destinations'}
    if profile == 'nonprod':
        keys.add('sitBranch')
    if not isinstance(config, dict) or set(config) - {'allowInsecureHttp'} != keys:
        raise ValueError(f'Expected fields for {profile}: {sorted(keys)} and optional allowInsecureHttp')
    allow_http = config.get('allowInsecureHttp', False)
    if not isinstance(allow_http, bool):
        raise ValueError('allowInsecureHttp must be true or false')
    if not all(literal(config[key]) for key in BINDINGS):
        raise ValueError('Use nonempty literal settings')
    url = urlsplit(config['repositoryUrl'])
    if (url.scheme not in ('http', 'https') or not url.hostname or url.username is not None
            or re.search(r'[\s"\\?#]', config['repositoryUrl']) or not url.path.endswith('.git')):
        raise ValueError('Expected an HTTP(S) GitLab .git URL without credentials, query or fragment')
    if url.scheme == 'http' and not allow_http:
        raise ValueError('HTTP exposes credentials and source. Set allowInsecureHttp: true for this repository to opt in.')
    refs = environment_refs(config, profile)
    entry = yaml.safe_load((root / BASE).read_text(encoding='utf-8-sig'))
    fields = {field['name']: field for field in entry['parameters']}
    entry['parameters'].remove(fields['gitlabBranch'])
    fields['environmentName']['displayName'] = '交付環境與機房（自動選擇 GitLab 分支）'
    for field, key in CHOICES.items():
        values = list(refs) if key == 'environments' else config[key]
        if not isinstance(values, list) or not values or not all(map(literal, values)):
            raise ValueError(f'{key} must be a nonempty list of strings')
        fields[field].update(default=values[0], values=values)
    for directory in config['destinations']:
        path = PureWindowsPath(directory)
        if not re.match(r'^[A-Za-z]:\\', directory) or len(path.parts) < 2 or '..' in path.parts:
            raise ValueError('Expected a local absolute directory below a drive root')
    stage = entry['stages'][0]
    stage['template'] = ('../../../' if nested else '../../') + stage['template']
    stage['parameters'].update({key: config[key] for key in BINDINGS})
    params = stage['parameters']
    params['allowInsecureHttp'] = allow_http and url.scheme == 'http'
    if len(set(refs.values())) == 1:
        params['sourceRef'] = next(iter(refs.values()))
    else:
        del params['sourceRef']
        for name, ref in refs.items():
            escaped = name.replace("'", "''")
            condition = "${{ if eq(parameters.environmentName, '" + escaped + "') }}"
            params[condition] = {'sourceRef': ref}
    return entry


def entry_bytes(entry, profile):
    return (f'# {profile} | 請在維護端設定後重新產生。\n' + yaml.safe_dump(
        entry, allow_unicode=True, sort_keys=False, width=200)).encode('utf8')


def system_entries(root, profile, system, config):
    common = {'poolName', 'agentName', 'environments'}
    if set(config) != common | {'repositories'}:
        raise ValueError('Expected poolName, agentName, environments and repositories')
    repos = config['repositories']
    if not isinstance(repos, list) or not repos:
        raise ValueError('Expected a nonempty repositories list')
    files, selected, choices = {}, [], []
    identifiers, destinations = set(), set()
    shared = {key: config[key] for key in common}
    for repo in repos:
        if not isinstance(repo, dict) or not literal(repo.get('name')) or common.intersection(repo):
            raise ValueError('Repository must have a name and inherit system settings')
        name = repo['name']
        if not re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9_.-]*', name) or name.endswith('.'):
            raise ValueError(f'Invalid repository name: {name}')
        ident = re.sub(r'[.-]', '_', name)
        if not re.fullmatch(r'[a-zA-Z0-9_]+', ident) or ident.lower() in identifiers:
            raise ValueError(f'Invalid or duplicate repository ID: {name}')
        identifiers.add(ident.lower())
        settings = {**shared, **{k: v for k, v in repo.items() if k != 'name'}}
        entry = render(root, settings, profile, nested=True)
        files[f'pipelines/{system}/{name}/file-delivery.yml'] = entry_bytes(entry, profile)
        if len(repos) == 1:
            return files
        for directory in settings['destinations']:
            path = PureWindowsPath(directory)
            if path in destinations:
                raise ValueError('Joint delivery requires separate destination directories')
            destinations.add(path)
        toggle = f'include_{ident}'
        choices.append(dict(name=toggle, displayName=f'交付 {name}', type='boolean', default=False))
        params = entry['stages'][0]['parameters']
        item = dict(id=ident, name=name, artifact=f'selected-files-{ident}')
        for key, value in params.items():
            if key in ('repositoryUrl', 'variableGroup', 'sourceRef', 'allowInsecureHttp') or key.startswith('${{'):
                item[key] = value
        for field in entry['parameters']:
            key = field['name']
            if key not in ('sourcePath', 'gitlabCommitSha', 'destination'):
                continue
            param = f'{key}_{ident}'
            choices.append({**field, 'name': param, 'displayName': name + '｜' + field['displayName']})
            item[key] = '${{ parameters.' + param + ' }}'
        selected.append({'${{ if eq(parameters.' + toggle + ', true) }}': [item]})
    global_keys = {'environmentName', 'targetMode', 'vmName', 'tags', 'maxParallel', 'extract'}
    controls = [p for p in entry['parameters'] if p['name'] in global_keys]
    args = {key: value for key, value in params.items() if key in global_keys | {'poolName', 'agentName'}}
    args['repositories'] = selected
    joint = {'trigger': 'none', 'pr': 'none', 'parameters': controls + choices, 'stages': [
        {'template': '../../templates/system-delivery.yml', 'parameters': args}]}
    files[f'pipelines/{system}/system-delivery.yml'] = entry_bytes(joint, profile)
    return files


def service_list(names):
    if (not isinstance(names, list) or not names or
            not all(literal(n) and re.fullmatch(r'[\w][\w. $()@-]{0,255}', n) for n in names) or
            len({n.casefold() for n in names}) != len(names)):
        raise ValueError('Expected ordered, unique Windows service names')
    return ','.join(names)


def service_entry(root, settings, environments, report_pool, report_agent):
    if isinstance(settings, list):
        settings = {name: settings for name in environments}
    if not isinstance(settings, dict) or not settings or not settings.keys() <= set(environments):
        raise ValueError('windowsServices must reference configured environments')
    entry = yaml.safe_load((root / 'azure-pipelines-windows-services.yml').read_bytes())
    fields = {p['name']: p for p in entry['parameters']}
    fields['environmentName'].update(displayName='服務環境與機房', values=list(settings), default=next(iter(settings)))
    entry['parameters'] = [p for p in entry['parameters']
                           if p['name'] not in {'serviceNames', 'reportPoolName', 'reportAgentName'}]
    job = entry['jobs'][0]
    del job["${{ if contains(parameters.serviceNames, '$(') }}"]
    report_job = entry['jobs'][1]
    report_job['template'] = '../../templates/windows-services-report.yml'
    report_job['parameters']['reportPoolName'] = report_pool
    report_job['parameters']['reportAgentName'] = report_agent
    step = job['strategy']['rolling']['deploy']['steps'][-1]
    step['template'] = '../../' + step['template']
    params = step['parameters']
    del params['serviceNames']
    for name, plan in settings.items():
        if isinstance(plan, list):
            plan = {'default': plan}
        if not isinstance(plan, dict) or not plan or set(plan) - {'default', 'vms'}:
            raise ValueError(f'{name}: expected a service list or default/vms')
        vms = plan.get('vms', {})
        if (not isinstance(vms, dict) or ('vms' in plan and not vms) or
                not all(literal(vm) and vm != '-' for vm in vms) or
                len({vm.casefold() for vm in vms}) != len(vms)):
            raise ValueError(f'{name}: invalid or duplicate VM resource names')
        data = {'environment': name, 'default': service_list(plan['default']) if 'default' in plan else None,
                'vms': {vm: service_list(names) for vm, names in vms.items()}}
        condition = "${{ if eq(parameters.environmentName, '" + name.replace("'", "''") + "') }}"
        params[condition] = {'servicePlan': json.dumps(data, ensure_ascii=False)}
    return entry


def package(root, profile):
    files = {name: (root / name).read_bytes() for name in SHARED}
    configs = root / 'configs' / profile
    sources = sorted(configs.glob('*.yml'))
    if not sources:
        raise ValueError(f'No application configs under {configs}')
    for source in sources:
        if not re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9_.-]*', source.stem) or source.stem.endswith('.'):
            raise ValueError(f'Invalid application ID: {source.stem}')
        try:
            config = yaml.safe_load(source.read_text(encoding='utf-8-sig'))
            delivery = {k: v for k, v in config.items() if k != 'windowsServices'} if isinstance(config, dict) else config
            if isinstance(delivery, dict) and 'repositories' in delivery:
                files.update(system_entries(root, profile, source.stem, delivery))
            else:
                entry = render(root, delivery, profile)
                files[f'pipelines/{source.stem}/file-delivery.yml'] = entry_bytes(entry, profile)
            if 'windowsServices' in config:
                environments = [name for group in config['environments'].values() for name in group]
                services = service_entry(root, config['windowsServices'], environments,
                                         config['poolName'], config['agentName'])
                files[f'pipelines/{source.stem}/windows-services.yml'] = entry_bytes(services, profile)
        except (ValueError, yaml.YAMLError) as exc:
            raise ValueError(f'{source}: {exc}') from exc
        # Re-serialize only validated settings, leaving local comments behind.
        files[f'configs/{source.name}'] = yaml.safe_dump(config, allow_unicode=True, sort_keys=False).encode('utf8')
    manifest = {'profile': profile, 'sha256': hashes(files)}
    files['release.json'] = (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode('utf8')
    return files


def hashes(files):
    return {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}


def validate_output(target, profile, files, check):
    if not target.exists():
        if check:
            raise ValueError(f'Missing output: {target}')
        return
    if target.is_symlink() or not target.is_dir():
        raise ValueError(f'Invalid output folder: {target}')
    current = {p.relative_to(target).as_posix(): p.read_bytes() for p in target.rglob('*') if p.is_file()}
    if check:
        if current != files:
            raise ValueError(f'Stale output: {target}')
        return
    if current:
        metadata = json.loads(current.pop('release.json', b'{}'))
        if metadata != {'profile': profile, 'sha256': hashes(current)}:
            raise ValueError(f'Refusing to replace unmanaged or edited files in {target}')


def build(root, profiles, check=False):
    outputs = {profile: package(root, profile) for profile in profiles}
    dist = root / 'dist'
    for profile, files in outputs.items():
        validate_output(dist / profile, profile, files, check)
    if check:
        print('Verified:', ', '.join(profiles))
        return
    dist.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dist) as staging:
        for profile, files in outputs.items():
            folder = Path(staging) / profile
            for name, content in files.items():
                path = folder / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
        for profile in profiles:
            target = dist / profile
            previous = Path(staging) / (profile + '-previous')
            if target.exists():
                target.rename(previous)
            try:
                (Path(staging) / profile).rename(target)
            except OSError:
                if previous.exists():
                    previous.rename(target)
                raise
            print('Generated', target)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', choices=PROFILES, help='Build one profile only (default: both)')
    parser.add_argument('--check', action='store_true', help='Verify generated folders without writing')
    args = parser.parse_args()
    try:
        build(ROOT, (args.profile,) if args.profile else PROFILES, args.check)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
