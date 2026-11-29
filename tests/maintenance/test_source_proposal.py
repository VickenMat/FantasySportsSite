"""Fixed acceptance target; absence is pending implementation, never a skipped success."""
import unittest
from _document_contracts import load, validate_source_proposal

class ArtifactAcceptance(unittest.TestCase):
    def test_reviewed_artifact_contract(self):
        self.assertTrue(validate_source_proposal(load('docs/product/historical-source-proposals.json')))

if __name__ == '__main__':
    unittest.main()
