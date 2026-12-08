"""Which identities leave the provider this playground used to register. No other test covers that choice."""

import unittest

import platform_identity


PROVIDERS = [
    {"id": "platform", "name": "Gravitee Access Management"},
    {"id": "extra", "name": platform_identity.EXTRA},
]


class Plan(unittest.TestCase):
    def test_agents_on_the_extra_provider_are_detached_and_it_is_deleted(self):
        identities = [
            {"agent": "desk", "provider": {"id": "extra", "name": platform_identity.EXTRA}},
            {"agent": "kept", "provider": {"id": "platform", "name": "Gravitee Access Management"}},
        ]
        detach, provider = platform_identity.plan(PROVIDERS, identities)
        self.assertEqual(detach, ["desk"])
        self.assertEqual(provider, "extra")

    def test_a_platform_with_no_extra_provider_is_left_alone(self):
        detach, provider = platform_identity.plan([PROVIDERS[0]], [])
        self.assertEqual((detach, provider), ([], None))

    def test_the_seed_record_drops_the_extra_provider(self):
        records = [
            {"kind": "identity-provider", "name": platform_identity.EXTRA, "id": "extra"},
            {"kind": "agent-application", "name": "ACME Hotels Booking Desk", "id": "app"},
        ]
        self.assertEqual(platform_identity.without_extra(records), [records[1]])

    def test_a_paged_list_and_a_bare_list_both_yield_rows(self):
        self.assertEqual(platform_identity.listed({"data": [{"id": "a"}]}), [{"id": "a"}])
        self.assertEqual(platform_identity.listed([{"id": "b"}]), [{"id": "b"}])
