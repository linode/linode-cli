import json

import pytest

from tests.integration.conftest import create_vpc_w_subnet
from tests.integration.helpers import (
    BASE_CMDS,
    Capability,
    delete_target_id,
    exec_test_command,
    get_random_region_with_caps,
    get_random_text,
)
from tests.integration.linodes.fixtures import TEST_REGION
from tests.integration.networking.fixtures import (  # noqa: F401
    create_nat_gateway,
)


@pytest.fixture
def get_test_vpc_w_subnet():
    vpc_json = create_vpc_w_subnet()
    vpc_id = str(vpc_json["id"])

    yield vpc_id

    delete_target_id(target="vpcs", id=vpc_id)


@pytest.fixture
def get_test_vpc_wo_subnet():
    label = get_random_text(5) + "-label"

    vpc_id = exec_test_command(
        BASE_CMDS["vpcs"]
        + [
            "create",
            "--label",
            label,
            "--region",
            TEST_REGION,
            "--ipv6.range",
            "auto",
            "--no-headers",
            "--text",
            "--format=id",
        ]
    )

    yield vpc_id

    delete_target_id(target="vpcs", id=vpc_id)


@pytest.fixture
def get_test_vpc_w_rdma_type():
    # GPUDirect RDMA capability not available for now
    # region = get_random_region_with_caps(
    #     required_capabilities=[Capabilities.VPCs, Capabilities.GPUDirectRDMA]
    # )
    region = get_random_region_with_caps(
        required_capabilities=[Capability.VPCs]
    )
    label = get_random_text(5) + "-test-rdma-vpc"

    vpc_id = exec_test_command(
        BASE_CMDS["vpcs"]
        + [
            "create",
            "--label",
            label,
            "--region",
            region,
            "--vpc_type",
            "rdma",
            "--no-headers",
            "--text",
            "--format=id",
        ]
    )

    yield vpc_id

    delete_target_id(target="vpcs", id=vpc_id)


@pytest.fixture
def get_test_subnet(create_nat_gateway, get_test_vpc_wo_subnet):
    vpc_id = get_test_vpc_wo_subnet
    gateway, _ = create_nat_gateway
    label = get_random_text(5) + "-label"
    subnet_id = exec_test_command(
        BASE_CMDS["vpcs"]
        + [
            "subnet-create",
            "--label",
            label,
            "--ipv4",
            "10.0.0.0/24",
            "--natgateway",
            str(gateway["id"]),
            vpc_id,
            "--text",
            "--no-headers",
            "--delimiter=,",
        ]
    ).split(",")[0]

    yield vpc_id, subnet_id


@pytest.fixture
def get_test_subnet_w_rdma_type(get_test_vpc_w_rdma_type):
    vpc_id = get_test_vpc_w_rdma_type
    label = get_random_text(5) + "-test-rdma-subnet"
    subnet_id = exec_test_command(
        BASE_CMDS["vpcs"]
        + [
            "subnet-create",
            "--label",
            label,
            "--ipv4",
            "10.0.0.0/24",
            vpc_id,
            "--text",
            "--no-headers",
            "--delimiter=,",
        ]
    ).split(",")[0]

    yield vpc_id, subnet_id


@pytest.fixture
def create_vpc_with_ipv4(request):
    params = getattr(request, "param", None)
    params = params.split() if params else []
    region = get_random_region_with_caps(
        required_capabilities=[
            Capability.VPCs,
            Capability.CustomVPCIPv4Ranges,
        ]
    )
    label = get_random_text(5) + "-label"

    vpc_id = exec_test_command(
        BASE_CMDS["vpcs"]
        + ["create", "--label", label, "--region", region]
        + params
        + ["--no-headers", "--text", "--format=id"]
    )

    yield vpc_id

    delete_target_id(target="vpcs", id=vpc_id)


@pytest.fixture
def create_vpc_with_ipv6(request):
    ipv6_range = getattr(request, "param", None)
    ipv6_range = ipv6_range if ipv6_range else "auto"
    label = get_random_text(5) + "-vpc-label"
    region = get_random_region_with_caps(
        required_capabilities=[Capability.VPCs]
    )

    vpc_data = json.loads(
        exec_test_command(
            BASE_CMDS["vpcs"]
            + [
                "create",
                "--label",
                label,
                "--region",
                region,
                "--ipv6.range",
                ipv6_range,
                "--json",
            ]
        )
    )[0]

    yield vpc_data

    delete_target_id(target="vpcs", id=str(vpc_data["id"]))
