import contextlib
import io
from argparse import ArgumentParser
from unittest.mock import patch

import pytest
from rich.console import Console

from linodecli import OutputMode
from linodecli.arg_helpers import register_args
from linodecli.overrides import (
    OUTPUT_OVERRIDES,
    databases_mysql_config_view_output,
    databases_postgres_config_view_output,
    databases_valkey_config_view_output,
)


class MockConsole:
    """
    Mock rich console that captures the most recently printed table.
    """

    table = None

    def print(self, output):
        MockConsole.table = output


def _get_printed_parameter_names():
    return list(MockConsole.table.columns[0]._cells)


def _get_printed_parameter_types():
    return list(MockConsole.table.columns[1]._cells)


class TestOverrides:
    """
    Unit tests for linodecli.overrides
    """

    @pytest.mark.parametrize(
        "mode", [OutputMode.table, OutputMode.ascii_table, OutputMode.markdown]
    )
    @pytest.mark.parametrize("action", ["keys-create", "keys-list"])
    def test_object_storage_key_truncation(
        self, mock_cli, list_operation_for_output_tests, action, mode
    ):
        operation = list_operation_for_output_tests
        operation.command = "object-storage"
        operation.action = action
        mock_cli.output_handler.mode = mode
        mock_cli.output_handler.columns = "cool"
        secret = "UNIQUESECRETKEY0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        output = io.StringIO()
        console = Console(file=output, width=28, color_system=None)

        with patch(
            "linodecli.output.output_handler.rprint",
            lambda *args, **kwargs: console.print(*args),
        ):
            operation.process_response_json(
                {"cool": secret}, mock_cli.output_handler
            )

        # Rich folds long values across rows; reconstruct the cell content.
        rendered = "".join(
            line.strip("│| ") for line in output.getvalue().splitlines()
        )
        if action == "keys-create":
            assert secret in rendered
            assert "…" not in rendered
        else:
            assert secret not in rendered
            assert "…" in rendered

    def test_domains_zone_file(
        self, mock_cli, list_operation_for_overrides_test
    ):
        response_json = {"zone_file": ["line 1", "line 2"]}
        override_signature = ("domains", "zone-file", OutputMode.delimited)

        list_operation_for_overrides_test.command = "domains"
        list_operation_for_overrides_test.action = "zone-file"
        mock_cli.output_handler.mode = OutputMode.delimited

        stdout_buf = io.StringIO()

        with contextlib.redirect_stdout(stdout_buf):
            list_operation_for_overrides_test.process_response_json(
                response_json, mock_cli.output_handler
            )

        assert stdout_buf.getvalue() == "line 1\nline 2\n"

        # Validate that the override will continue execution if it returns true
        def patch_func(*a):
            OUTPUT_OVERRIDES[override_signature](*a)
            return True

        with (
            patch(
                "linodecli.baked.operation.OUTPUT_OVERRIDES",
                {override_signature: patch_func},
            ),
            patch.object(mock_cli.output_handler, "print") as p,
        ):
            list_operation_for_overrides_test.process_response_json(
                response_json, mock_cli.output_handler
            )
            assert p.called

        # Change the action to bypass the override
        stdout_buf = io.StringIO()

        list_operation_for_overrides_test.action = "zone-notfile"
        mock_cli.output_handler.mode = OutputMode.delimited

        with contextlib.redirect_stdout(stdout_buf):
            list_operation_for_overrides_test.process_response_json(
                response_json, mock_cli.output_handler
            )

        assert stdout_buf.getvalue() != "line 1\nline 2\n"

    @pytest.mark.parametrize("no_headers", [False, True])
    def test_types_region_prices_list(
        self,
        mock_cli,
        list_operation_for_overrides_test,
        capsys,
        monkeypatch,
        no_headers,
    ):
        response_json = {
            "data": [
                {
                    "addons": {
                        "backups": {
                            "price": {"hourly": 0.008, "monthly": 5},
                            "region_prices": [
                                {
                                    "hourly": 0.0096,
                                    "id": "us-east",
                                    "monthly": 6,
                                }
                            ],
                        }
                    },
                    "class": "standard",
                    "disk": 81920,
                    "gpus": 0,
                    "id": "g6-standard-2",
                    "label": "Linode 4GB",
                    "memory": 4096,
                    "network_out": 1000,
                    "price": {"hourly": 0.03, "monthly": 20},
                    "region_prices": [
                        {"hourly": 0.036, "id": "us-east", "monthly": 24}
                    ],
                    "successor": None,
                    "transfer": 4000,
                    "vcpus": 2,
                }
            ],
            "page": 1,
            "pages": 1,
            "results": 1,
        }

        list_operation_for_overrides_test.command = "linodes"
        list_operation_for_overrides_test.action = "types"
        args = ["linodes", "types"]
        if no_headers:
            args.append("--no-headers")
        parsed = register_args(ArgumentParser(add_help=False)).parse_args(args)
        mock_cli.output_handler.configure(parsed)
        monkeypatch.setenv("COLUMNS", "240")

        list_operation_for_overrides_test.process_response_json(
            response_json, mock_cli.output_handler
        )

        cells = capsys.readouterr().out.split()
        for value in ("g6-standard-2", "0.03", "20", "us-east", "0.036", "24"):
            assert value in cells
        price_headers = {"price.hourly", "price.monthly", "hourly", "monthly"}
        assert price_headers.intersection(cells) == (
            set() if no_headers else price_headers
        )

    def test_valkey_config_output_handles_flat_parameters(self):
        response_json = {
            "backup_minute": {
                "type": ["integer", "null"],
                "example": 30,
                "minimum": 0,
                "maximum": 59,
                "requires_restart": False,
                "description": "Backup minute.",
            },
            "valkey_persistence": {
                "type": "string",
                "enum": ["off", "rdb"],
                "requires_restart": True,
                "description": "Persistence mode.",
            },
        }

        with patch("linodecli.overrides.Console", return_value=MockConsole()):
            assert not databases_valkey_config_view_output(response_json)

        assert _get_printed_parameter_names() == [
            "backup_minute",
            "valkey_persistence",
        ]
        assert _get_printed_parameter_types() == ["integer | null", "string"]
        assert (
            "databases",
            "valkey-config-view",
            OutputMode.table,
        ) in OUTPUT_OVERRIDES

    def test_existing_database_config_output_preserves_list_types(self):
        response_json = {
            "settings": {
                "nullable": {"type": ["null", "string"], "description": ""}
            }
        }
        for output in (
            databases_mysql_config_view_output,
            databases_postgres_config_view_output,
        ):
            with patch(
                "linodecli.overrides.Console", return_value=MockConsole()
            ):
                output(response_json)
            assert _get_printed_parameter_types() == ["['null', 'string']"]
