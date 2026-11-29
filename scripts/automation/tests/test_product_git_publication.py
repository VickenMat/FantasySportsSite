"""Pinned publication command fixtures; zero actual network or main Git writes."""
from unittest import mock
from test_product_support import ProductFixture
from engine import SafetyError

class PublicationTests(ProductFixture):
 def test_normal_verified_integration_push_pins_sha_not_moving_main(self):
  commit='a'*40;calls=[];state=self.dev.state();row={'integration_commit':commit,'integration_complete':True,'push_pending':True}
  def git(*args,**kwargs):
   if args==('branch','--show-current'):return b'main\n'
   if args==('remote','get-url','origin'):return b'https://github.com/VickenMat/FantasySportsSite.git\n'
   if args==('rev-parse','HEAD'):return (commit+'\n').encode()
   if 'push'in args:calls.append(args);return b''
   raise AssertionError('Unexpected Git operation')
  with mock.patch.object(self.dev,'guard'),mock.patch.object(self.dev,'git',side_effect=git):self.dev.push_verified(row,state)
  self.assertEqual(calls,[('-c','credential.helper=osxkeychain','push','origin',commit+':refs/heads/main')])
  self.assertFalse(row['push_pending'])
 def test_changed_head_is_not_published_as_part_of_an_older_verified_integration(self):
  calls=[];row={'associated_commit':'a'*40,'integration_complete':True,'push_pending':True}
  def git(*args,**kwargs):
   if args==('branch','--show-current'):return b'main\n'
   if args==('remote','get-url','origin'):return b'https://github.com/VickenMat/FantasySportsSite.git\n'
   if args==('rev-parse','HEAD'):return b'bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\n'
   calls.append(args);raise AssertionError('Unexpected network operation')
  with mock.patch.object(self.dev,'guard'),mock.patch.object(self.dev,'git',side_effect=git):
   with self.assertRaises(SafetyError):self.dev.push_verified(row,self.dev.state())
  self.assertEqual(calls,[]);self.assertTrue(row['push_pending'])
