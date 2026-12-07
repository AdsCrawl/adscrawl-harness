"""Validate the human-facing metadata contract without network or browser sessions."""
import json
import unittest
from pathlib import Path

CATALOG = json.loads((Path(__file__).parents[1] / 'catalog/domain-skills.json').read_text())


class CatalogTests(unittest.TestCase):
    def test_inventory_and_pinned_sources(self):
        skills = CATALOG['skills']
        self.assertEqual(len(skills), CATALOG['counts']['hostDirectories'])
        self.assertEqual(len({s['slug'] for s in skills}), len(skills))
        self.assertRegex(CATALOG['sourceRef'], r'^main@[a-f0-9]{40}$')
        self.assertEqual(sum(s['listOnWebsite'] for s in skills), CATALOG['counts']['listedOnWebsite'])
        for skill in skills:
            self.assertIn(CATALOG['sourceRef'].split('@')[1], skill['upstreamUrl'])

    def test_listed_entries_have_bilingual_scoped_metadata(self):
        for skill in CATALOG['skills']:
            if not skill['listOnWebsite']:
                continue
            with self.subTest(slug=skill['slug']):
                self.assertTrue(skill['summary'])
                self.assertRegex(skill['summaryZh'], r'[\u4e00-\u9fff]')
                self.assertIn(skill['approach'], ['api', 'browser', 'mixed'])
                self.assertTrue(skill['listedFiles'])
                self.assertTrue(set(skill['listedFiles']).issubset(skill['files']))
                self.assertFalse(set(skill['listedFiles']) & {'checkout.md', 'posting.md', 'compose.md', 'mailbox-warmup.md'})
                self.assertIn('not-live-tested-with-adscrawl', skill['flags'])

    def test_excluded_workflows_are_not_listed(self):
        listed = {s['slug'] for s in CATALOG['skills'] if s['listOnWebsite']}
        self.assertFalse(listed & {'browser-use-cloud', 'frontier', 'jetblue', 'alaska', 'bigbang-hr', 'salesforce', 'spreadshirt', 'gmail', 'outlook', 'smartlead'})

    def test_host_metadata_is_scoped_and_explicit(self):
        for skill in CATALOG['skills']:
            self.assertEqual(len(skill['hosts']), len(set(skill['hosts'])))
            for host in skill['hosts']:
                self.assertRegex(host, r'^(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}$')
                self.assertTrue(any(s['host'] == host and s['file'] in skill['listedFiles'] for s in skill['hostSources']))
            if skill['listOnWebsite'] and not skill['hosts']:
                self.assertTrue(skill['hostNotes'])
                self.assertRegex(skill['hostNotesZh'], r'[\u4e00-\u9fff]')

    def test_packaged_source_manifest_matches_catalog(self):
        pin = json.loads((Path(__file__).parents[1] / 'skills/references/domain-skills-source.json').read_text())
        for key in ('sourceRepo', 'sourcePath', 'sourceRef'):
            self.assertEqual(pin[key], CATALOG[key])
        self.assertRegex(pin['archiveSha256'], r'^[a-f0-9]{64}$')


if __name__ == '__main__':
    unittest.main()
