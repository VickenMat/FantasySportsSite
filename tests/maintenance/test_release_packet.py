"""Fixed acceptance target; absence is pending implementation, never a skipped success."""
import unittest
from _document_contracts import load, validate_release_packet

class ArtifactAcceptance(unittest.TestCase):
    def test_reviewed_artifact_contract(self):
        self.assertTrue(validate_release_packet(load('docs/product/release-acceptance-packet.json')))

if __name__ == '__main__':
    unittest.main()
