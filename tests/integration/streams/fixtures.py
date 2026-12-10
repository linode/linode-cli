import json
import os
from typing import Any, Dict, Mapping

import pytest
import requests

from linodecli.cli import logger
from tests.integration.helpers import (
    BASE_CMDS,
    delete_target_id,
    exec_test_command,
    get_random_region_with_caps,
    get_random_text,
    wait_for_condition,
)


@pytest.fixture(scope="function")
def create_object_storage_buckets():
    label = "stream-cli-test-" + get_random_text()
    region = get_random_region_with_caps(
        required_capabilities=["Linodes", "Object Storage"]
    )
    token = os.getenv("LINODE_CLI_TOKEN")
    if token is None:
        raise ValueError("LINODE_CLI_TOKEN environment variable is not set. ")
    host = os.getenv("LINODE_CLI_API_HOST")
    if host is None:
        raise ValueError(
            "LINODE_CLI_API_HOST environment variable is not set. "
        )
    version = os.getenv("LINODE_CLI_API_VERSION")
    if version is None:
        raise ValueError(
            "LINODE_CLI_API_VERSION environment variable is not set. "
        )

    url = f"https://{host}/{version}/object-storage/buckets"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    response = requests.post(
        url,
        headers=headers,
        timeout=30,
        json={"label": label, "region": region},
    )
    response.raise_for_status()

    yield response.json()
    cluster = response.json()["cluster"]
    _empty_bucket(f"https://{host}/{version}", headers, label, region, cluster)
    delete_bucket = requests.delete(
        f"{url}/{region}/{label}", headers=headers, timeout=30
    )
    delete_bucket.raise_for_status()


def _empty_bucket(
    base_url: str,
    headers: Mapping[str, str | bytes],
    bucket: str,
    region: str,
    cluster: str,
):
    response_list_objects = requests.get(
        f"{base_url}/object-storage/buckets/{cluster}/{bucket}/object-list",
        headers=headers,
        timeout=30,
    )
    response_list_objects.raise_for_status()
    for obj in response_list_objects.json()["data"]:
        generate_delete_request = requests.post(
            f"{base_url}/object-storage/buckets/{region}/{bucket}/object-url",
            headers=headers,
            timeout=30,
            json={"name": obj["name"], "method": "DELETE"},
        )
        generate_delete_request.raise_for_status()
        response_remove_object = requests.delete(
            generate_delete_request.json()["url"], headers=headers, timeout=30
        )
        response_remove_object.raise_for_status()


@pytest.fixture(scope="function")
def create_stream(create_destination_akamai_object_storage_type):
    label = "stream_cli_test_" + get_random_text(8)
    result_create = exec_test_command(
        BASE_CMDS["streams"]
        + [
            "create",
            "--label",
            label,
            "--type",
            "audit_logs",
            "--destinations",
            str(create_destination_akamai_object_storage_type["id"]),
            "--json",
        ],
    )
    result_create_json = json.loads(result_create)[0]
    yield result_create_json
    wait_for_condition(
        20,
        3000,
        is_expected_stream_status,
        str(result_create_json["id"]),
        "active",
    )
    delete_target_id(
        "streams",
        str(result_create_json["id"]),
    )


@pytest.fixture
def create_object_storage_keys(create_object_storage_buckets):
    label = "destination_cli_test_" + get_random_text(8)
    result_keys = exec_test_command(
        BASE_CMDS["object-storage"]
        + [
            "keys-create",
            "--label",
            label,
            "--bucket_access",
            '[{"region": "'
            + create_object_storage_buckets["region"]
            + '", "bucket_name": "'
            + create_object_storage_buckets["label"]
            + '", "permissions": "read_write" }]',
            "--text",
            "--no-headers",
            "--delimiter",
            ",",
            "--format",
            "access_key,secret_key,id",
        ]
    ).split(",")
    yield result_keys[0], result_keys[1], create_object_storage_buckets[
        "label"
    ], create_object_storage_buckets["s3_endpoint"]
    delete_target_id("object-storage", str(result_keys[2]), "keys-delete")


@pytest.fixture(scope="function")
def create_destination_akamai_object_storage_type(create_object_storage_keys):
    get_random_region_with_caps(required_capabilities=["Linodes"])

    label = get_random_text(8) + "_destination_cli_test"
    result_create_destination = exec_test_command(
        BASE_CMDS["streams"]
        + [
            "destination-create",
            "--label",
            label,
            "--type",
            "akamai_object_storage",
            "--details.host",
            create_object_storage_keys[3],
            "--details.bucket_name",
            create_object_storage_keys[2],
            "--details.path",
            "audit-logs",
            "--details.access_key_secret",
            create_object_storage_keys[1],
            "--details.access_key_id",
            create_object_storage_keys[0],
            "--delimiter",
            ",",
            "--json",
        ]
    )
    create_destination_json = json.loads(result_create_destination)
    yield create_destination_json[0]
    try:
        exec_test_command(
            BASE_CMDS["streams"]
            + [
                "destination-view",
                str(create_destination_json[0]["id"]),
                "--delimiter",
                ",",
                "--text",
            ],
        )
    except RuntimeError as error:
        if "Request failed: 404" not in str(error):
            raise
        logger.debug("Destination already deleted, skipping deletion.")
    else:
        delete_target_id(
            "streams",
            str(create_destination_json[0]["id"]),
            "destination-delete",
        )


def is_expected_stream_status(stream_id: "str", status: "str"):
    try:
        result = exec_test_command(
            BASE_CMDS["streams"]
            + [
                "view",
                stream_id,
                "--format",
                "status",
                "--text",
                "--no-headers",
            ]
        )
    except RuntimeError as response_error:
        if "Request failed: 404" not in str(response_error):
            return False
        else:
            raise RuntimeError(response_error)
    return status == result
