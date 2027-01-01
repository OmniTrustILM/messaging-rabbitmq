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

    def test_shell_does_not_expand_the_credentials(self):
        container = test_container({'global': {'messaging': {'username': 'user', 'password': 'pass$word'}}})
        self.assertIn({'name': 'RABBITMQ_TEST_PASSWORD', 'value': 'pass$word'}, container['env'])
        self.assertNotIn('pass$word', container['command'][-1])


if __name__ == '__main__':
    unittest.main()
