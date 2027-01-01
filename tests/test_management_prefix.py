"""The management interface is served under /mq only with remote access."""
import unittest

from helm_render import object_by_name, render

PREFIX = 'management.path_prefix = /mq'
REMOTE_ACCESS = {'global': {'messaging': {'remoteAccess': True}}}


def broker_config(values):
    config_map = object_by_name(render(values), 'ConfigMap', 'messaging-configmap-messaging-rabbitmq')
    return config_map['data']['messaging.rabbitmq.conf'].splitlines()


def test_container(values):
    pods = [obj for obj in render(values) if obj['kind'] == 'Pod']
    return pods[0]['spec']['containers'][0]


def test_command(values):
    return test_container(values)['command'][-1]


class ManagementPrefixTest(unittest.TestCase):
    def test_broker_has_the_prefix_only_with_remote_access(self):
        self.assertNotIn(PREFIX, broker_config({}))
        self.assertIn(PREFIX, broker_config(REMOTE_ACCESS))

    def test_test_pod_calls_the_address_of_the_broker(self):
        secret = {'existingSecret': 'external'}
        for messaging in ({}, secret):
            with self.subTest(messaging=messaging):
                command = test_command({'global': {'messaging': messaging}})
                self.assertIn('--fail', command)
                self.assertIn('messaging-service:15672/api/overview', command)
                command = test_command({'global': {'messaging': {**messaging, 'remoteAccess': True}}})
                self.assertIn('messaging-service:15672/mq/api/overview', command)

    def test_test_pod_takes_the_credentials_of_the_broker(self):
        for messaging, secret in [({'username': 'user', 'password': 'pass$$word'}, 'messaging-secret-messaging-rabbitmq'),
                                  ({'existingSecret': 'external'}, 'external')]:
            with self.subTest(secret=secret):
                env = {entry['name']: entry for entry in test_container({'global': {'messaging': messaging}})['env']}
                for name, key in [('RABBITMQ_TEST_USER', 'messaging.username'),
                                  ('RABBITMQ_TEST_PASSWORD', 'messaging.password')]:
                    self.assertEqual(env[name], {
                        'name': name, 'valueFrom': {'secretKeyRef': {'name': secret, 'key': key}}})


if __name__ == '__main__':
    unittest.main()
