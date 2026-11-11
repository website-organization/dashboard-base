from copy import deepcopy

from app.hosting_resources import validate_resources
from app.test_cases.measurement_fixtures import MeasurementCase


class HostingResourceValueCases(MeasurementCase):
    def test_resource_cpu_and_memory_values_require_consistent_finite_measurements(self):
        resources = self.value["resources"]
        validate_resources(resources)
        for component, changes in [
            ("cpu", {"cores": 0}),
            ("cpu", {"cores": 4097}),
            ("cpu", {"cores": True}),
            ("cpu", {"idle_ticks": 10001}),
            ("cpu", {"steal_ticks": 10001}),
            ("cpu", {"load": [0, 0]}),
            ("cpu", {"load": [0, float("nan"), 0]}),
            ("cpu", {"load": [0, float("inf"), 0]}),
            ("cpu", {"total_ticks": -1}),
            ("memory", {"total_bytes": 0}),
            ("memory", {"available_bytes": resources["memory"]["total_bytes"] + 1}),
            ("memory", {"swap_free_bytes": 1}),
            ("memory", {"available_bytes": True}),
        ]:
            with self.subTest(component=component, changes=changes), self.assertRaises(ValueError):
                validate_resources({**resources, component: {**resources[component], **changes}})
        for cores in [1, 4096]:
            with self.subTest(cores=cores):
                validate_resources({**resources, "cpu": {**resources["cpu"], "cores": cores}})

    def test_resource_origin_and_network_errors_are_explicit_instead_of_empty_success(self):
        resources = self.value["resources"]
        unknown = {"status": None, "seconds": None, "error": "Own connection failed"}
        validate_resources({**resources, "origin": unknown})
        for changes in [
            {"status": None},
            {"status": 99},
            {"status": 600},
            {"status": True},
            {"seconds": -0.1},
            {"seconds": None},
            {"seconds": float("inf")},
            {"error": "own"},
            {"error": "x" * 81},
        ]:
            with self.subTest(origin=changes), self.assertRaises(ValueError):
                validate_resources({**resources, "origin": {**resources["origin"], **changes}})
        for changes in [{"rx_errors": -1}, {"tx_errors": 0.5}, {"rx_dropped": True}, {"reported_link_bps": 0}]:
            with self.subTest(network=changes), self.assertRaises(ValueError):
                validate_resources({**resources, "network": {**resources["network"], **changes}})

    def test_request_window_distinguishes_genuine_zero_traffic_and_unknown_measurement(self):
        resources = self.value["resources"]
        zero = {"window_seconds": 300, "requests": 0, "server_errors": 0, "response_p95_seconds": None, "complete": True}
        unknown = {"window_seconds": 300, "requests": None, "server_errors": None, "response_p95_seconds": None, "complete": False}
        for request in [zero, unknown, resources["requests"]]:
            with self.subTest(request=request):
                validate_resources({**resources, "requests": request})
        for request in [
            {**zero, "response_p95_seconds": 0.1},
            {**zero, "server_errors": 1},
            {**zero, "requests": True},
            {**zero, "window_seconds": 299},
            {**zero, "complete": 1},
            {**unknown, "complete": True},
            {**unknown, "server_errors": 0},
            {**resources["requests"], "server_errors": None},
            {**resources["requests"], "response_p95_seconds": None},
            {**resources["requests"], "response_p95_seconds": 3601},
        ]:
            with self.subTest(request=request), self.assertRaises(ValueError):
                validate_resources({**resources, "requests": request})

    def test_resource_structure_requires_every_component_without_mutating_input(self):
        original = deepcopy(self.value["resources"])
        for component in original:
            for value in [None, [], {}, {**original[component], "extra": True}]:
                with self.subTest(component=component, value=value), self.assertRaises(ValueError):
                    validate_resources({**original, component: value})
            with self.subTest(missing=component), self.assertRaises(ValueError):
                validate_resources({name: value for name, value in original.items() if name != component})
        self.assertEqual(self.value["resources"], original)
