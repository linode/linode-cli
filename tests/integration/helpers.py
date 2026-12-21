import json
import os
import random
import re
import subprocess
import time
from enum import Enum
from string import ascii_lowercase
from typing import Callable, Container, Iterable, List, TypeVar

from linodecli.exit_codes import ExitCodes

BASE_URL = "https://api.linode.com/v4/"
INVALID_HOST = "https://wrongapi.linode.com"
SUCCESS_STATUS_CODE = 0
FAILED_STATUS_CODE = 256
COMMAND_JSON_OUTPUT = ["--suppress-warnings", "--no-defaults", "--json"]

DEFAULT_REGION = (
    "pl-labkrk-2"
    if "devcloud" in os.getenv("LINODE_CLI_API_HOST", "")
    else "us-ord"
)

# TypeVars for generic type hints below
T = TypeVar("T")

MODULES = [
    "account",
    "alerts",
    "domains",
    "linodes",
    "nodebalancers",
    "betas",
    "databases",
    "domains",
    "events",
    "image",
    "images",
    "image-sharegroups",
    "image-upload",
    "firewalls",
    "kernels",
    "linodes",
    "lke",
    "longview",
    "maintenance",
    "managed",
    "monitor",
    "natgateways",
    "networking",
    "obj",
    "object-storage",
    "placement",
    "profile",
    "regions",
    "ssh",
    "stackscripts",
    "streams",
    "tickets",
    "tags",
    "users",
    "vlans",
    "volumes",
    "vpcs",
]
BASE_CMDS = {module: ["linode-cli", module] for module in MODULES}

SENSITIVE_ARG_NAMES = {
    "--access_key_secret",
    "--access_key",
    "--details.access_key_secret",
    "--details.access_key_id",
    "--token",
    "--password",
    "--secret",
    "--secret_key",
    "--bucket_access",
}


class StrEnum(str, Enum):
    """
    Used for enums that are of type string.

    This class is a compatibility workaround for older Python versions
    where built-in enum.StrEnum is not available yet

    NOTE: Replace this with StrEnum once Python 3.10 has been EOL'd.
    See: https://docs.python.org/3/library/enum.html#enum.StrEnum
    """

    def __new__(cls, *values):
        value = str(*values)
        member = str.__new__(cls, value)
        member._value_ = value
        return member

    def __str__(self):
        return self._value_


class Capability(StrEnum):
    """
    An enum class that represents the capabilities that Linode offers
    across different regions and services.

    These capabilities indicate what services are available in each data center.
    """

    Linodes = "Linodes"
    NodeBalancers = "NodeBalancers"
    BlockStorage = "Block Storage"
    ObjectStorage = "Object Storage"
    ObjectStorageRegions = "Object Storage Access Key Regions"
    ObjectStorageEndpointTypes = "Object Storage Endpoint Types"
    Kubernetes = "Kubernetes"
    LKEHAControlPlanes = "LKE HA Control Planes"
    KubernetesEnterprise = "Kubernetes Enterprise"
    CloudFirewall = "Cloud Firewall"
    GPULinodes = "GPU Linodes"
    VLANs = "Vlans"
    VPCs = "VPCs"
    VPCsExtra = "VPCs Extra"
    MachineImages = "Machine Images"
    ManagedDatabases = "Managed Databases"
    ManagedDatabasesBeta = "Managed Databases Beta"
    BlockStorageMigrations = "Block Storage Migrations"
    Metadata = "Metadata"
    PremiumPlans = "Premium Plans"
    EdgePlans = "Edge Plans"
    DistributedPlans = "Distributed Plans"
    LKEControlPlaneACL = "LKE Network Access Control List (IP ACL)"
    AkamaiCloudLoadBalancer = "Akamai Cloud Load Balancer"
    SupportTicketSeverity = "Support Ticket Severity"
    SupportLiveChat = "Support Live Chat"
    Backups = "Backups"
    PlacementGroup = "Placement Group"
    DiskEncryption = "Disk Encryption"
    LADiskEncryption = "LA Disk Encryption"
    AkamaiRAMProtection = "Akamai RAM Protection"
    BlockStorageEncryption = "Block Storage Encryption"
    BlockStoragePerformanceB1 = "Block Storage Performance B1"
    BlockStoragePerformanceB1Default = "Block Storage Performance B1 Default"
    AkamaiCloudPulse = "Akamai Cloud Pulse"
    AkamaiCloudPulseLogs = "Akamai Cloud Pulse Logs"
    AkamaiCloudPulseLogsLKEEAudit = "Akamai Cloud Pulse Logs LKE-E Audit"
    ACLPLogsDatacenterLKEE = "ACLP Logs Datacenter LKE-E"
    SMTPEnabled = "SMTP Enabled"
    StackScripts = "StackScripts"
    NETINTQuadraT1U = "NETINT Quadra T1U"
    LinodeInterfaces = "Linode Interfaces"
    MaintenancePolicy = "Maintenance Policy"
    VPCDualStack = "VPC Dual Stack"
    VPCIPv6Stack = "VPC IPv6 Stack"
    CustomVPCIPv4Ranges = "Custom VPC IPv4 Ranges"
    NetworkLoadBalancer = "Network LoadBalancer"
    NATGateway = "NAT Gateway"
    KubernetesEnterpriseBYOVPC = "Kubernetes Enterprise BYO VPC"
    KubernetesEnterpriseDualStack = "Kubernetes Enterprise Dual Stack"
    CloudFirewallRuleSet = "Cloud Firewall Rule Set"
    CloudFirewallPrefixLists = "Cloud Firewall Prefix Lists"
    CloudFirewallPrefixListCurrentReferences = (
        "Cloud Firewall Prefix List Current References"
    )
    GPUDirectRDMA = "GPUDirect RDMA"


def get_random_text(length: int = 10):
    return "".join(random.choice(ascii_lowercase) for _ in range(length))


def wait_for_condition(interval: int, timeout: int, condition: Callable, *args):
    start_time = time.time()
    while True:
        result = condition(*args)

        if result:
            break

        if time.time() - start_time > timeout:
            raise TimeoutError("SSH timeout expired")

        # Evil
        time.sleep(interval)


def exec_test_command(args: List[str]):
    process = subprocess.run(
        args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    if process.returncode != 0:
        raise RuntimeError(
            f"Command failed with exit code {process.returncode}\n"
            f"Command: {' '.join(_redact_args(args))}\n"
            f"Stdout:\n{process.stdout}\n"
            f"Stderr:\n{process.stderr}"
        )
    return process.stdout.rstrip()


def exec_failing_test_command(
    args: List[str], expected_code: int = ExitCodes.REQUEST_FAILED
):
    process = subprocess.run(args, stderr=subprocess.PIPE, text=True)

    if process.returncode != expected_code:
        raise AssertionError(
            f"Expected exit code {expected_code}, got {process.returncode}\n"
            f"Command: {' '.join(_redact_args(args))}\n"
            f"Stdout:\n{process.stdout}\n"
            f"Stderr: {process.stderr}"
        )

    return process.stderr.rstrip()


# Delete/Remove helper functions (mainly used in clean-ups after tests)
def delete_target_id(
    target: str,
    id: str,
    delete_command: str = "delete",
    service_type: str = None,
    use_retry: bool = False,
    retries: int = 3,
    delay: int = 80,
):
    if service_type:
        command = ["linode-cli", target, delete_command, service_type, id]
    else:
        command = ["linode-cli", target, delete_command, id]

    if use_retry:
        last_exc = None
        for attempt in range(retries):
            try:
                subprocess.run(
                    command,
                    check=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                return  # success
            except Exception as e:
                last_exc = e
                if attempt < retries - 1:
                    time.sleep(delay)
        # If all retries fail, raise
        raise RuntimeError(
            f"Error executing command '{' '.join(command)}' after {retries} retries: {last_exc}"
        )

    try:
        subprocess.run(
            command,
            check=True,  # Raises CalledProcessError on non-zero exit
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
    except Exception as e:
        raise RuntimeError(
            f"Error executing command '{' '.join(command)}': {e}"
        )


def count_lines(text: str):
    return len(list(filter(len, text.split("\n"))))


def assert_headers_in_lines(headers, lines):
    for header in headers:
        assert header in lines[0]


def contains_at_least_one_of(target: Container[T], search_for: Iterable[T]):
    return any(v in target for v in search_for)


def retry_exec_test_command_with_delay(
    args: List[str], retries: int = 3, delay: int = 2
):
    for attempt in range(retries):
        process = subprocess.run(args, stdout=subprocess.PIPE, text=True)

        # Check if the command succeeded
        if process.returncode == 0:
            return process.stdout.rstrip()
        else:
            print(
                f"Attempt {attempt + 1} failed, retrying in {delay} seconds..."
            )
            time.sleep(delay)

    assert process.returncode == 0, f"Command failed after {retries} retries"
    return process.stdout.rstrip()


def get_random_region_with_caps(
    required_capabilities: List[Capability], site_type: str = "core"
):
    json_regions_data = exec_test_command(
        ["linode-cli", "regions", "ls", "--json"]
    )

    # Parse regions JSON data
    regions = json.loads(json_regions_data)

    matching_regions = [
        region
        for region in regions
        if all(cap in region["capabilities"] for cap in required_capabilities)
        and region["site_type"] == site_type
    ]

    # Extract the region ids
    matching_region_ids = [region["id"] for region in matching_regions]

    return random.choice(matching_region_ids) if matching_region_ids else None


def assert_help_actions_list(expected_actions, help_output):
    output_actions = re.findall(r"│\s(\S+(?:,\s)?\S+)\s*│", help_output)
    for expected_action in expected_actions:
        assert expected_action in output_actions


def assert_help_parameters_list_for_command(expected_parameters, help_output):
    for expected_parameter in expected_parameters:
        assert re.search(
            rf"^\s*--{re.escape(expected_parameter)}(?=\s|:)",
            help_output,
            re.MULTILINE,
        ), f"Missing help parameter: --{expected_parameter}"


def view_command_attribute(
    command: str, action: str, item_id: str, attribute: str
) -> str:
    return exec_test_command(
        BASE_CMDS[command]
        + [
            action,
            item_id,
            "--text",
            "--no-header",
            "--format",
            attribute,
        ]
    )


def check_attribute_value(
    command: str, action: str, item_id: str, attribute: str, expected_val: str
) -> bool:
    result = view_command_attribute(command, action, item_id, attribute)
    return expected_val in result


def _redact_args(args: List[str]) -> List[str]:
    redacted = []
    hide_next = False
    for arg in args:
        if hide_next:
            redacted.append("***REDACTED***")
            hide_next = False
            continue

        # handle `--flag value` form
        if arg in SENSITIVE_ARG_NAMES:
            redacted.append(arg)
            hide_next = True
            continue

        # handle `--flag=value` form
        if "=" in arg and arg.split("=", 1)[0] in SENSITIVE_ARG_NAMES:
            flag = arg.split("=", 1)[0]
            redacted.append(f"{flag}=***REDACTED***")
            continue

        redacted.append(arg)
    return redacted
