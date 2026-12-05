"""Validate per-node PBS slots and record host models for distributed runs."""
from collections import Counter
import re
import subprocess

HOST = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.-]*$")


def allocation(nodefile, expected_nodes, cpus_per_node=8):
    lines = [line.strip() for line in nodefile.splitlines() if line.strip()]
    if any(not HOST.fullmatch(host) for host in lines):
        raise ValueError("invalid hostname in PBS nodefile")
    counts = Counter(lines)
    if len(counts) != expected_nodes or len(lines) != expected_nodes * cpus_per_node:
        raise ValueError("node or per-node CPU allocation differs from request")
    if any(slots != cpus_per_node for slots in counts.values()):
        raise ValueError("each node must have its own requested CPU allocation")
    return dict(sorted(counts.items()))


def model_from_lscpu(output):
    models = [line.split(":", 1)[1].strip() for line in output.splitlines()
              if line.startswith("Model name:")]
    if len(models) != 1 or not models[0]:
        raise ValueError("CPU model missing or ambiguous")
    return models[0]


def validate_models(models):
    """Keep every observed CPU model; mixed hosts are a latency covariate."""
    if not models or any(not model for model in models.values()):
        raise ValueError("missing CPU model")
    return dict(models)


def probe_hosts(hosts, runner=subprocess.run):
    results = {}
    for host in hosts:
        if not HOST.fullmatch(host):
            raise ValueError("invalid host")
        completed = runner(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
                            host, "lscpu"], check=True, capture_output=True, text=True)
        results[host] = model_from_lscpu(completed.stdout)
    validate_models(results)
    return results


def leader_slots(nodefile, expected_nodes, cpus_per_node=8):
    """Return the first PBS rank per host, in nodefile order.

    pbsdsh rank indices refer to slots, not unique hosts. Launching every
    slot would start duplicate servers; allocation validation requires each
    node's own requested CPU count, while total slots scale with node count.
    """
    allocation(nodefile, expected_nodes, cpus_per_node)
    hosts = [line.strip() for line in nodefile.splitlines() if line.strip()]
    seen = set()
    leaders = []
    for rank, host in enumerate(hosts):
        if host not in seen:
            leaders.append((host, rank))
            seen.add(host)
    return leaders


def worker_commands(nodefile, expected_nodes, worker_script, log_dir, command,
                    cpus_per_node=8):
    """Build argument vectors; the caller owns launch, lifetime and cleanup.

    Absolute staged paths avoid reliance on a pbsdsh task's sparse PATH.
    Passing an argv, never a shell string, preserves argument boundaries.
    """
    from pathlib import PurePosixPath
    if (not PurePosixPath(worker_script).is_absolute()
            or not PurePosixPath(log_dir).is_absolute()
            or not command or not PurePosixPath(command[0]).is_absolute()):
        raise ValueError("worker, log directory and command must be absolute")
    return [["pbsdsh", "-n", str(rank), "--", "/bin/bash", worker_script,
             log_dir, host, *command]
            for host, rank in leader_slots(nodefile, expected_nodes, cpus_per_node)]
