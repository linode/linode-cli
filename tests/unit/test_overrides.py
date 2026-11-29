import contextlib
import io
from unittest.mock import patch

import pytest
from rich.console import Console

from linodecli import OutputMode
from linodecli.overrides import OUTPUT_OVERRIDES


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

    def test_types_region_prices_list(
        self, mock_cli, list_operation_for_overrides_test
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

        override_signature = ("linodes", "types", OutputMode.table)

        list_operation_for_overrides_test.command = "linodes"
        list_operation_for_overrides_test.action = "types"
        mock_cli.output_handler.mode = OutputMode.table

        stdout_buf = io.StringIO()

        with contextlib.redirect_stdout(stdout_buf):
            list_operation_for_overrides_test.process_response_json(
                response_json, mock_cli.output_handler
            )

        rows = stdout_buf.getvalue().split("\n")
        # assert that the overridden table has the new columns
        assert len(rows[1].split(rows[1][0])) == 15
