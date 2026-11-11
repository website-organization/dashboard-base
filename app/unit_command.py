import json
import resource
import sys


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (90, 90))
    from app.admin_test_catalog import unit_tests
    from app.unit_result import execute_unit

    if len(sys.argv) != 2 or sys.argv[1] not in unit_tests:
        raise SystemExit("Unbekannter Unit-Test")
    identifier = sys.argv[1]
    print(json.dumps(execute_unit(identifier, unit_tests[identifier]), ensure_ascii=True))


if __name__ == "__main__":
    main()
