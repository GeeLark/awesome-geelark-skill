import unittest
from unittest.mock import Mock, patch

if __name__ == "__main__" and not __package__:
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.runtime.readiness import rows, unused_configured_ips, wait_installed


class ReadinessTests(unittest.TestCase):
    def test_overlap_rejected_even_when_total_matches(self):
        f = Mock(side_effect=[{'total':2,'items':[{'id':'a'}]}, {'total':2,'items':[{'id':'a'}]}])
        with self.assertRaises(ValueError):
            rows(['phone','list'], 'items', fetch=f)

    def test_compare_hosts_not_ports_or_credentials(self):
        proxies = [{'id':str(i), 'serialNo':i, 'server':host, 'password':'fixture'}
                   for i, host in enumerate(['192.0.2.1','192.0.2.2','192.0.2.3'])]
        def env(host):
            return {'proxy':{'server':host,'port':999}}
        self.assertEqual(unused_configured_ips(proxies,[env('192.0.2.1')],[env('192.0.2.2')]),
                         [{'id':'2','serialNo':2,'server':'192.0.2.3'}])

    def test_bad_proxy_error_omits_input(self):
        with self.assertRaises(ValueError) as caught:
            unused_configured_ips([], [{"proxy": {"server": "private.invalid"}}], [])
        self.assertNotIn("private.invalid", str(caught.exception))

    def test_unknown_usage_fails_closed(self):
        for bad in [{}, {'proxy':{'server':'rotating.invalid'}}]:
            with self.assertRaises(ValueError):
                unused_configured_ips([], [bad], [])

    @patch('scripts.runtime.readiness.sleep')
    def test_waits_for_platform_and_exact_device_version(self, pause):
        def page(status):
            return {'total':1,'items':[{'packageName':'pkg','versionName':'2','installStatus':status}]}
        f = Mock(side_effect=[page(0),page(1),page(1)])
        dev = Mock()
        dev.app_info.side_effect = [{'versionName':'1'},{'versionName':'2'}]
        self.assertTrue(wait_installed('phone','pkg','2',dev,fetch=f)['platform_and_device_verified'])
        self.assertEqual(f.call_count,3)
        self.assertEqual(dev.app_info.call_count,2)

    def test_unknown_status_not_treated_as_installed(self):
        f = Mock(return_value={'total':1,'items':[{'packageName':'p','versionName':'v','installStatus':None}]})
        with self.assertRaises(RuntimeError):
            wait_installed('phone','p','v',Mock(),fetch=f)

    @patch('scripts.ui.navigation_session.sleep')
    def test_cold_start_recovers_without_action(self, pause):
        from scripts.ui.navigation_session import NavigationSession
        dev = Mock()
        dev.app_current.return_value = {'package':'p'}
        dev.dump_hierarchy.side_effect = ['<hierarchy/>', '<hierarchy><node package="p" text="Ready"/></hierarchy>']
        with NavigationSession(dev, parallel=False) as nav:
            self.assertIn('Ready', nav.observe_ready(screenshot=False).state.visible_texts)
            self.assertEqual(nav.metrics['actions'], 0)
        self.assertEqual(dev.dump_hierarchy.call_count, 2)

    def test_observation_error_not_retried_as_loading(self):
        from scripts.ui.navigation_session import NavigationSession, NavigationError
        dev = Mock()
        dev.app_current.side_effect = ConnectionError()
        with NavigationSession(dev, parallel=False) as nav:
            with self.assertRaises(NavigationError):
                nav.observe_ready(screenshot=False)
        self.assertEqual(dev.app_current.call_count, 1)

    def test_catalog_and_readiness_overlap_without_a_write(self):
        from threading import Barrier
        from scripts.runtime import readiness as r
        gate = Barrier(2, timeout=2)
        def lookup(args, key, **kwargs):
            self.assertEqual(args[:3], ['phone','app','installable-list'])
            gate.wait()
            return [{'packageName':'pkg','appVersionInfoList':[{'id':'v2','versionName':'2'}]}]
        def ready(phone, timeout):
            gate.wait()
            return 'verified'
        with patch.object(r,'rows',side_effect=lookup), patch.object(r,'_wait_running',side_effect=ready):
            plan=r.ready_app_plan('p','pkg','2',search='name')
        self.assertEqual((plan['version_id'],plan['ready_receipt']),('v2','verified'))

    def test_prefetch_does_not_substitute_build(self):
        from scripts.runtime import readiness as r
        for versions in [[],[{'versionName':'other','id':'x'}],[{'versionName':'2','id':'a'},{'versionName':'2','id':'b'}]]:
            with patch.object(r,'rows',return_value=[{'packageName':'pkg','appVersionInfoList':versions}]), patch.object(r,'_wait_running'):
                with self.assertRaises(ValueError):
                    r.ready_app_plan('p','pkg','2',search='name')

    def test_receipt_reuse_is_short_lived_and_phone_bound(self):
        from scripts.runtime import cli_connection as b
        with patch.object(b.shutil,'which',return_value='adb'), patch.object(b,'_wait_running') as check, patch.object(b,'cli_json',side_effect=RuntimeError('end of fixture')), patch.object(b.time,'monotonic',return_value=10):
            with self.assertRaises(b.ConnectionError):
                b.connect_phone('p',recent_ready=b._ReadyReceipt('q',9))
            for ts in (9,0,11):
                with self.assertRaisesRegex(RuntimeError,'end of fixture'):
                    b.connect_phone('p',recent_ready=b._ReadyReceipt('p',ts))
            self.assertEqual(check.call_count,2)

    def test_only_unambiguous_window_replaces_u2_query(self):
        from scripts.ui.navigation_session import NavigationSession
        d=Mock()
        line='  mCurrentFocus=Window{123abc u0 com.example/.Main}'
        def check(output):
            d.shell.return_value=Mock(output=output,exit_code=0)
            with NavigationSession(d) as nav:
                result=nav._foreground()
                if not nav.fast_focus:
                    before=d.shell.call_count
                    nav._foreground()
                    self.assertEqual(d.shell.call_count,before)
                return result
        self.assertEqual(check(line),{'package':'com.example','activity':'.Main'})
        for text in (line+'\n'+line,'mCurrentFocus=null','mCurrentFocus=Window{123abc u0 NotificationShade}'):
            self.assertEqual(check(text),d.app_current.return_value)
        self.assertEqual(d.app_current.call_count,6)


if __name__ == "__main__":
    unittest.main()
