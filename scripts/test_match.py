import unittest
from match_and_rank import match

class TestMatch(unittest.TestCase):
    def test_filters(self):
        cfg = dict(skills=['AWS','CI/CD'],salary_target=200000)
        job = dict(title='Shared Services Manager',location='Plano, TX',company='Example',
                   url='https://example.org',source='test',published_at='',
                   summary='AWS CI/CD $190,000 - $230,000')
        for patch,expected in [({},True),({'location':'US Remote'},True),
            ({'location':'Remote Canada'},False),({'location':'Austin, TX'},False),
            ({'title':'Lead DevOps Engineer'},True),({'title':'Platform Marketing Manager'},False),
            ({'summary':'AWS CI/CD $120K - $175K'},False),({'summary':'AWS CI/CD'},False),
            ({'url':'javascript:void(0)'},False)]:
            with self.subTest(patch=patch):
                self.assertEqual(bool(match(job|patch,cfg)),expected)
