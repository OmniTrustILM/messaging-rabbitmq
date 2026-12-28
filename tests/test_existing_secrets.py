"""Render the chart with an existing messaging Secret; no cluster access is required."""
import unittest

from helm_render import object_by_name, render


def messaging_values(shared, global_name='', local_name=''):
    return {'global': {'config': {'enabled': shared}, 'messaging': {'existingSecret': global_name}},
            'messaging': {'existingSecret': local_name}}


class ExistingSecretTest(unittest.TestCase):
    def assert_ref(self, statefulset, env_name, secret_name, key):
        entries = [entry for container in statefulset['spec']['template']['spec']['containers']
                   for entry in container['env'] if entry['name'] == env_name]
        self.assertEqual(entries, [{'name': env_name, 'valueFrom': {'secretKeyRef': {'name': secret_name, 'key': key}}}])

    def test_chart_managed_secret_names_are_refused(self):
        # Reusing a generated name would remove that Secret during an upgrade.
        cases = [messaging_values(shared, global_name=name) for shared in (False, True)
                 for name in ('messaging-secret', 'messaging-secret-messaging-rabbitmq')]
        cases.append(messaging_values(False, local_name='messaging-secret-messaging-rabbitmq'))
        for values in cases:
            with self.subTest(values=values), self.assertRaisesRegex(AssertionError, 'chart-managed'):
                render(values)

    def test_shared_configuration_requires_the_global_secret(self):
        with self.assertRaisesRegex(AssertionError, 'global.messaging.existingSecret'):
            render(messaging_values(True, local_name='local-messaging'))

    def test_existing_secret_replaces_the_generated_one(self):
        for shared, global_name, expected in [(False, '', 'local-messaging'),
                                              (False, 'global-messaging', 'global-messaging'),
                                              (True, 'global-messaging', 'global-messaging')]:
            with self.subTest(shared=shared, global_name=global_name):
                objects = render(messaging_values(shared, global_name, 'local-messaging'))
                self.assertFalse([obj for obj in objects if obj['kind'] == 'Secret'
                                  and obj['metadata']['name'].startswith('messaging-secret')])
                statefulset = object_by_name(objects, 'StatefulSet', 'messaging-statefulset')
                self.assert_ref(statefulset, 'RABBITMQ_DEFAULT_PASS', expected, 'messaging.password')

    def test_definitions_and_cookie_come_from_the_existing_secret(self):
        generated = object_by_name(render({}), 'StatefulSet', 'messaging-statefulset')['spec']
        statefulset = object_by_name(render(messaging_values(False, 'external-messaging')),
                                     'StatefulSet', 'messaging-statefulset')
        self.assert_ref(statefulset, 'RABBITMQ_ERLANG_COOKIE', 'external-messaging', 'messaging.cookie')
        spec = statefulset['spec']
        definitions = next(volume['secret'] for volume in spec['template']['spec']['volumes'] if volume.get('secret'))
        self.assertEqual(definitions['secretName'], 'external-messaging')
        self.assertEqual(definitions['items'], [{'key': 'messaging.definitions.json', 'path': 'definitions.json'}])
        annotations = spec['template']['metadata']['annotations']
        self.assertNotIn('checksum/secret', annotations)
        self.assertEqual(annotations['checksum/config'], generated['template']['metadata']['annotations']['checksum/config'])
        self.assertEqual(spec['volumeClaimTemplates'], generated['volumeClaimTemplates'])


if __name__ == '__main__':
    unittest.main()
