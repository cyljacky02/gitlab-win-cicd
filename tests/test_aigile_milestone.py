"""Validate the Aigile milestone review deck: layout geometry, contrast, content and native PPTX output."""
from pathlib import Path
import sys
import tempfile
import unittest

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import render_aigile_milestone as deck
import render_poc_review as theme


def luminance(value):
    channels = [int(value.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return sum(
        (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) * w
        for c, w in zip(channels, (0.2126, 0.7152, 0.0722))
    )


class AigileMilestoneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = deck.load_source()
        cls.scenes = deck.make_scenes(cls.data)

    def test_ten_slides_in_order_with_notes(self):
        self.assertEqual(tuple(s['kind'] for s in self.data['slides']), deck.KINDS)
        self.assertEqual(len(self.scenes), 10)
        for d in self.data['slides']:
            self.assertGreater(len(d['notes']), 80, d['title'])
            self.assertTrue(d['ribbon'], d['title'])
            self.assertTrue(d['source'], d['title'])

    def test_key_domain_facts_and_placeholders_present(self):
        all_text = '\n'.join(
            item['value']
            for sc in self.scenes
            for item in sc.items
            if item['kind'] == 'text'
        )
        for required in (
            'alansid/aigile-oss',
            'cyljacky02/aigile-oss',
            'cyljacky02/aigile-oss-alansid',
            'Windows Server',
            'SQLite',
            'UX Agent',
            'PG Agent',
            '登入頁面優化',
            '專案開發部',
            '串接企業 AD',
            'RBAC',
            '多工作區',
            'React',
            '123 服務部',
            '預留展示區',
        ):
            self.assertIn(required, all_text)

        # Slide 4 (dev POC) must contain dashed screenshot placeholder boxes.
        dev_dashed = [i for i in self.scenes[3].items if i['kind'] == 'box' and i['dashed']]
        self.assertGreaterEqual(len(dev_dashed), 2)

    def test_geometry_text_fit_and_minimum_sizes(self):
        for n, scene in enumerate(self.scenes, 1):
            for i in scene.items:
                if i['kind'] == 'path':
                    self.assertTrue(
                        all(0 <= x <= theme.W and 0 <= y <= theme.H for x, y in i['points']),
                        (n, i['role']),
                    )
                    continue
                self.assertTrue(0 <= i['x'] <= i['x'] + i['w'] <= theme.W + 0.1, (n, i))
                self.assertTrue(0 <= i['y'] <= i['y'] + i['h'] <= theme.H + 0.1, (n, i))
                if i['kind'] == 'text':
                    self.assertLessEqual(i['measured'], i['h'] + 0.3, (n, i['value']))
                    for line in i['lines']:
                        self.assertLessEqual(theme.width(line, i['size'], i['bold']), i['w'], (n, line))
                    minimum = 11.5 if i['role'] == 'source' else 13
                    self.assertGreaterEqual(i['size'], minimum, (n, i['value']))

    def test_visible_text_lines_do_not_overlap(self):
        for n, scene in enumerate(self.scenes, 1):
            lines = []
            for i in scene.items:
                if i['kind'] != 'text':
                    continue
                for k, value in enumerate(i['lines']):
                    if not value.strip():
                        continue
                    w = theme.width(value, i['size'], i['bold'])
                    x = i['x'] + ((i['w'] - w) / 2 if i['align'] == 'center' else 0)
                    y = i['y'] + k * i['size'] * 1.27
                    lines.append((value, x, y, x + w, y + i['size'] * 1.18))
            for idx, a in enumerate(lines):
                for b in lines[idx + 1:]:
                    dx = min(a[3], b[3]) - max(a[1], b[1])
                    dy = min(a[4], b[4]) - max(a[2], b[2])
                    self.assertFalse(dx > 1 and dy > 1, f'page {n}: {a[0]} overlaps {b[0]}')

    def test_contrast_on_actual_surface(self):
        for n, scene in enumerate(self.scenes, 1):
            for index, item in enumerate(scene.items):
                if item['kind'] != 'text':
                    continue
                x = item['x'] + item['w'] / 2
                y = item['y'] + item['measured'] / 2
                bg = theme.PAPER
                for under in scene.items[:index]:
                    if (
                        under['kind'] == 'box'
                        and under['x'] <= x <= under['x'] + under['w']
                        and under['y'] <= y <= under['y'] + under['h']
                    ):
                        bg = under['fill']
                lo, hi = sorted([luminance(item['color']), luminance(bg)])
                minimum = 3 if item['size'] >= 24 or (item['bold'] and item['size'] >= 18.67) else 4.5
                self.assertGreaterEqual((hi + 0.05) / (lo + 0.05), minimum, (n, item['value'], item['color'], bg))

    def test_native_editable_pptx_without_embedded_pictures(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'deck.pptx'
            deck.save_pptx(self.data, self.scenes, path)
            prs = Presentation(path)
            self.assertEqual(len(prs.slides), 10)
            for idx, slide in enumerate(prs.slides, 1):
                self.assertTrue(slide.has_notes_slide, f'slide {idx} missing notes')
                self.assertTrue(slide.notes_slide.notes_text_frame.text.strip())
                for shape in slide.shapes:
                    self.assertNotEqual(shape.shape_type, MSO_SHAPE_TYPE.PICTURE, f'slide {idx} has bitmap')


if __name__ == '__main__':
    unittest.main()
