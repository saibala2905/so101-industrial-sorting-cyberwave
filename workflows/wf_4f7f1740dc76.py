"""Generated worker for a mission workflow.

DO NOT EDIT: this file is regenerated from the workflow definition each time the workflow is compiled.
"""


from __future__ import annotations

from concurrent.futures import CancelledError as _CwCancelledError
from contextlib import contextmanager as _cw_contextmanager
from cyberwave import Cyberwave
from cyberwave.workers.decode import decode_sample_payload
import base64 as _ds_b64
import builtins as _cw_builtins
import datetime as _ds_dt
import json
import logging
import logging as _logging
import re
import time as _cw_sjc_time
import time as _cw_time
import urllib.request as _ds_url
import uuid as _cw_uuid

WORKFLOW_UUID = '4f7f1740-dc76-4318-9f91-9bb29c39e68a'
TWIN_UUID = 'b5393cdc-80ef-4460-8dcc-244897bd2701'
ENVIRONMENT_UUID = 'ebc26709-5467-464c-b88d-c5a2ee357c11'
CYBERWAVE_LOG = True
CYBERWAVE_LOG_ERRORS = True

_cw_logger = logging.getLogger("cyberwave.workflows." + WORKFLOW_UUID)
def _cw_log_debug(msg, *args, **kwargs):
    if _cw_logger.isEnabledFor(logging.DEBUG):
        _cw_logger.debug(msg, *args, **kwargs)

# Silence urllib3 connection-pool churn at DEBUG. The backend
# closes idle keep-alive connections after a short timeout
# so every API call from the worker logs "Resetting dropped
# connection: <host>" — pure noise that drowns out node
# output. Stays at INFO+ for real network failures.
logging.getLogger("urllib3.connectionpool").setLevel(logging.INFO)

_cw_affected_runtime = None

def _cw_affect_once(client, mode):
    global _cw_affected_runtime
    if _cw_affected_runtime == mode:
        return
    client.affect(mode)
    _cw_affected_runtime = mode

class _CwWorkflowReporter:
    # Buffer lifecycle events; only flush to MQTT if a
    # non-trigger node finished or the run errored. Keeps
    # frame-driven hooks silent on idle ticks. Each event
    # carries the clock reading from when it was buffered:
    # flush time says nothing about when a node ran.
    def __init__(self, trigger_uuid, quiet=()):
        self._trigger_uuid = trigger_uuid
        # Nodes whose finishing alone doesn't make a run worth
        # publishing: a Buffer that only stored an item, and
        # the nodes before it that took no action.
        self._quiet = frozenset(quiet)
        self._events = []
        self._has_downstream_event = False
        self._has_error = False

    def node_started(self, node_uuid, **kwargs):
        _cw_logger.debug('Workflow node started: %s', node_uuid)
        kwargs.setdefault('started_at', _cw_time.time())
        self._events.append(('started', node_uuid, kwargs))

    def node_finished(self, node_uuid, **kwargs):
        _cw_logger.debug('Workflow node finished: %s', node_uuid)
        kwargs.setdefault('finished_at', _cw_time.time())
        self._events.append(('finished', node_uuid, kwargs))
        if node_uuid != self._trigger_uuid and node_uuid not in self._quiet:
            self._has_downstream_event = True

    def node_error(self, node_uuid, **kwargs):
        error = kwargs.get('error')
        _cw_logger.error('Workflow node failed: %s error=%s', node_uuid, error)
        kwargs.setdefault('finished_at', _cw_time.time())
        self._events.append(('error', node_uuid, kwargs))
        self._has_error = True

    def finished(self, **kwargs):
        status = kwargs.get('status', 'success')
        if status in ('success', 'canceled'):
            _cw_logger.debug('Workflow execution finished: status=%s', status)
            if status == 'canceled':
                self._has_downstream_event = True
        else:
            error_message = kwargs.get('error_message')
            _cw_logger.error('Workflow execution finished: status=%s error=%s', status, error_message)
            self._has_error = True
        self._events.append(('done', None, kwargs))

    @property
    def has_error(self):
        return self._has_error

    @property
    def should_publish(self):
        return self._has_downstream_event or self._has_error

    def flush_to(self, platform_reporter):
        if platform_reporter is None:
            return
        # This worker's source comes from the backend, which can
        # be newer than the SDK installed on the device: an SDK
        # without the timing kwargs would raise TypeError on
        # every node event, so drop them unless it says it
        # accepts them.
        timed = getattr(platform_reporter, 'reports_node_timing', False)
        for kind, node_uuid, kwargs in self._events:
            if not timed:
                kwargs = {
                    key: value
                    for key, value in kwargs.items()
                    if key not in ('started_at', 'finished_at')
                }
            if kind == 'started':
                platform_reporter.node_started(node_uuid, **kwargs)
            elif kind == 'finished':
                platform_reporter.node_finished(node_uuid, **kwargs)
            elif kind == 'error':
                platform_reporter.node_error(node_uuid, **kwargs)
            elif kind == 'done':
                platform_reporter.finished(**kwargs)

    def close_to(self, platform_reporter):
        # Only the run's final status, without its node events.
        if platform_reporter is None:
            return
        for kind, _node_uuid, kwargs in self._events:
            if kind == 'done':
                platform_reporter.finished(**kwargs)

def _cw_json_safe(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (bytes, bytearray, memoryview)):
        return {'type': 'bytes', 'size': len(value)}
    _shape = getattr(value, 'shape', None)
    _dtype = getattr(value, 'dtype', None)
    if _shape is not None and _dtype is not None:
        try:
            return {
                'type': 'ndarray',
                'shape': list(_shape),
                'dtype': str(_dtype),
            }
        except Exception:
            pass
    if isinstance(value, dict):
        return {str(k): _cw_json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_cw_json_safe(item) for item in value]
    return repr(value)

@_cw_contextmanager
def _cw_node_scope(reporter, node_uuid, input_data=None, activation_index=0, caller_uuid=None):
    reporter.node_started(
        node_uuid,
        input_data=input_data,
        activation_index=activation_index,
        caller_uuid=caller_uuid,
    )
    try:
        yield
    except _CwCancelledError:
        raise
    except Exception as _cw_node_err:
        reporter.node_error(
            node_uuid,
            error=str(_cw_node_err),
            activation_index=activation_index,
            caller_uuid=caller_uuid,
        )
        raise

try:
    _cw_affect_once(cw, 'simulation')
except Exception as _cw_affect_err:
    _cw_logger.error(
        'Could not select runtime mode %s at import: %s. Hooks are '
        'still subscribed; commands route with the default source '
        'type until the worker restarts.',
        'simulation',
        _cw_affect_err,
    )

@cw.on_workflow_cancel('b5393cdc-80ef-4460-8dcc-244897bd2701', workflow_uuid=WORKFLOW_UUID)
def _cw_on_workflow_cancel(payload, topic, ctx, client=None):
    _cw_canceled_uuid = (
        payload.get('execution_uuid') if isinstance(payload, dict) else None
    )
    (client or getattr(_cw_builtins, "cw", None) or globals().get("cw") or Cyberwave()).workflow_executions.mark_canceled(_cw_canceled_uuid)

from typing import Any
def _cw_sjc_coerce_float_map(
    raw: dict[str, Any], *, channel: str = "channel"
) -> dict[str, float]:
    """Keep finite floats only; skipped joints are logged, never silently dropped."""
    out: dict[str, float] = {}
    skipped: list[str] = []
    for key, value in raw.items():
        if value is None or isinstance(value, bool):
            skipped.append(str(key))
            continue
        try:
            coerced = float(value)
        except (TypeError, ValueError):
            skipped.append(str(key))
            continue
        if coerced != coerced or coerced in (float("inf"), float("-inf")):
            skipped.append(str(key))
            continue
        out[str(key)] = coerced
    if skipped:
        _logging.getLogger(__name__).warning(
            "Send Pose: skipped non-numeric %s values for joints %s",
            channel,
            skipped,
        )
    return out

def _cw_sjc_resolve_config(
    configured: dict[str, Any], input_data: dict[str, Any]
) -> dict[str, Any]:
    """Keep configured targets/channels unless explicitly wired to runtime input.

    Main edges also carry the previous command's resolved joint channels. A
    selected pose must not inherit those channels from another command/robot.
    This pure helper is also inlined into generated edge workers.
    """
    # Retain the existing runtime precedence for channel gates and joint filters.
    config = {**configured, **input_data}
    # A blank API-authored identity still defers to upstream input. Channels
    # retain presence semantics: an explicitly empty channel must stay empty.
    for key in ("twin_uuid", "pose_name"):
        if str(configured.get(key) or "").strip():
            config[key] = configured[key]
    for key in ("positions", "velocities", "efforts", "accelerations"):
        if key in configured:
            config[key] = configured[key]
    # Authored mappings only: this helper is inlined into edge workers, so it
    # cannot import ``authored_input_mappings``; entries ``WorkflowNode.save``
    # copied from ``parameters`` carry ``"origin": "parameter"``.
    mappings = {
        name: mapping
        for name, mapping in (configured.get("input_mappings") or {}).items()
        if not (isinstance(mapping, dict) and mapping.get("origin") == "parameter")
    }
    pose_is_mapped = "pose_name" in mappings and "pose_name" in input_data
    if pose_is_mapped and not str(input_data.get("pose_name") or "").strip():
        raise ValueError(
            "Send Pose pose_name mapping resolved to an empty value. Supply a "
            "saved pose name, or remove the mapping to use the configured pose."
        )
    if str(configured.get("pose_name") or "").strip() or pose_is_mapped:
        for channel in ("positions", "velocities", "efforts", "accelerations"):
            # The picker saves a channel snapshot with the pose name. It must
            # not override a different pose supplied by an explicit mapping.
            config[channel] = None if pose_is_mapped else configured.get(channel)
    for key in mappings:
        if key in input_data:
            config[key] = input_data[key]
    # Inheriting the upstream command is fine for one arm, but a second arm
    # chained on the main edge would silently mirror the first arm's command.
    target = str(config.get("twin_uuid") or "").strip()
    upstream = str(input_data.get("twin_uuid") or "").strip()
    owns_command = (
        str(configured.get("pose_name") or "").strip()
        or pose_is_mapped
        or configured.get("positions")
        or "positions" in mappings
    )
    inherits_command = input_data.get("positions") or input_data.get("pose_name")
    other_twin = bool(target and upstream and target != upstream)
    if other_twin and inherits_command and not owns_command:
        raise ValueError(
            f"No pose for {target}: set a pose or map positions; "
            f"not reusing {upstream}'s command."
        )
    return config


def _cw_sjc_resolve_channels(
    static_pos, static_vel, static_eff, static_acc, runtime,
    include_positions, include_velocities, include_efforts, include_accelerations,
    joint_filter, commandable_joints=None,
):
    positions = dict(static_pos)
    velocities = dict(static_vel)
    efforts = dict(static_eff)
    accelerations = dict(static_acc)
    runtime = runtime or {}
    for _channel, _dst in (
        ("positions", positions),
        ("velocities", velocities),
        ("efforts", efforts),
        ("accelerations", accelerations),
    ):
        _src = runtime.get(_channel)
        if isinstance(_src, dict):
            _dst.update(_cw_sjc_coerce_float_map(_src, channel=_channel))
    # Runtime model/upstream values obey the same contract as saved poses.
    if commandable_joints is not None:
        _allowed = set(commandable_joints)
        positions = {_k: _v for _k, _v in positions.items() if _k in _allowed}
        velocities = {_k: _v for _k, _v in velocities.items() if _k in _allowed}
        efforts = {_k: _v for _k, _v in efforts.items() if _k in _allowed}
        accelerations = {
            _k: _v for _k, _v in accelerations.items() if _k in _allowed
        }
    if joint_filter is not None:  # Explicit Joint Update: restrict to selection
        _allow = set(joint_filter)
        positions = {_k: _v for _k, _v in positions.items() if _k in _allow}
        velocities = {_k: _v for _k, _v in velocities.items() if _k in _allow}
        efforts = {_k: _v for _k, _v in efforts.items() if _k in _allow}
        accelerations = {_k: _v for _k, _v in accelerations.items() if _k in _allow}
    # Tri-state include: None = data-driven (rate channels on iff present).
    _inc_pos = True if include_positions is None else include_positions
    _inc_vel = bool(velocities) if include_velocities is None else include_velocities
    _inc_eff = bool(efforts) if include_efforts is None else include_efforts
    _inc_acc = (
        bool(accelerations) if include_accelerations is None
        else include_accelerations
    )
    resolved = (
        positions if (_inc_pos and positions) else None,
        velocities if (_inc_vel and velocities) else None,
        efforts if (_inc_eff and efforts) else None,
        accelerations if (_inc_acc and accelerations) else None,
    )
    # Mirrors the cloud resolver: nothing consumes an acceleration command yet.
    if resolved[3] and not any(resolved[:3]):
        raise ValueError('Accelerations on their own move nothing yet: no simulator or driver acts on an acceleration command. Turn on Positions, Velocities or Efforts and send them with the accelerations.')
    if not any(resolved):
        raise ValueError(
            "Send Pose has no commandable values to send. Check the robot's "
            "independent joints, input mapping and enabled control channels."
        )
    return resolved


def _cw_sjc_build_payload(positions, velocities, efforts, accelerations, source_type):
    # sim_tele -> target_* (the only field the plant actuates on); tele -> measured
    # (what the drivers read). Mirrors joint_command_publishes_targets.
    payload = {"source_type": source_type, "timestamp": _cw_sjc_time.time()}
    _prefix = "target_" if source_type == 'sim_tele' else ""
    for _channel, _values in (
        ("positions", positions),
        ("velocities", velocities),
        ("efforts", efforts),
        ("accelerations", accelerations),
    ):
        if _values:
            payload[_prefix + _channel] = _values
    return payload



def _cw_sjc_edge_alive(client, twin_uuid, timeout_s):
    """True if an ``edge_health`` heartbeat is observed for *twin_uuid*.

    Live only; the worker has no database, so the transport is the only evidence.
    MQTT first because the health publisher always writes there, even where commands
    travel over Zenoh; Zenoh is the fallback for a worker with no MQTT client, and
    needs the topic to declare ``also_use_zenoh``.
    """
    _mqtt = getattr(client, "mqtt", None)
    if _mqtt is not None:
        _prefix = getattr(_mqtt, "topic_prefix", "") or ""
        _topic = _prefix + "cyberwave/twin/" + twin_uuid + "/edge_health"
        _waiter = getattr(_mqtt, "wait_for_message", None)
        if callable(_waiter):
            try:
                return _waiter(_topic, timeout_s) is not None
            except Exception:
                pass  # fall through to Zenoh rather than trusting a broken probe

    _zenoh = getattr(client, "zenoh", None) or getattr(client, "databus", None)
    if _zenoh is not None:
        _waiter = getattr(_zenoh, "wait_for_message", None)
        if callable(_waiter):
            try:
                return _waiter("cyberwave/twin/" + twin_uuid + "/edge_health",
                               timeout_s) is not None
            except Exception:
                return False

    # Nothing to listen on is a capability gap, not evidence of death: publish rather
    # than break a working deployment. Silence on a listenable transport does block.
    _logging.getLogger(__name__).warning(
        "Send Pose: cannot verify edge liveness for twin %s (no subscribable "
        "transport on this worker); publishing without the check",
        twin_uuid,
    )
    return True

def _ds_fetch_image_bytes(url):
    if not isinstance(url, str) or not url:
        raise ValueError('data_source: image_url must be a non-empty string')
    if url.startswith('data:'):
        try:
            _, encoded = url.split(',', 1)
        except ValueError as exc:
            raise ValueError('data_source: malformed data: URL') from exc
        return _ds_b64.b64decode(encoded)
    with _ds_url.urlopen(url, timeout=30) as resp:
        return resp.read()

def _ds_resolve_depth_handle(twin, *, node_uuid):
    for entry in (twin.capabilities.get('sensors') or []):
        if not isinstance(entry, dict):
            continue
        if str(entry.get('type')) == 'depth':
            _raw = entry.get('id') or entry.get('name')
            sid = str(_raw) if _raw else None
            return twin._imaging_handle(sensor_id=sid)
    raise ValueError(
        'Data Source node ' + str(node_uuid) + ' with data_type='
        "'twin_depth'" + ' frame_source=' + "'mqtt'" + ' requires '
        'a sensor with type="depth" declared in twin.capabilities'
    )

def _ds_window_names(value):
    if isinstance(value, str):
        value = value.split(',')
    if not isinstance(value, (list, tuple)):
        return []
    return [str(v).strip() for v in value if str(v).strip()]


def _ds_window_int(value):
    if value is None or value == '' or isinstance(value, bool):
        return None
    # Whole numbers only, as the cloud reads them; anything else (12.5)
    # goes through as is, so the endpoint refuses it as the cloud does.
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        # ASCII digits only: str.isdigit also accepts '²', which int refuses.
        text = value.strip()
        digits = text[1:] if text.startswith('-') else text
        if digits.isascii() and digits.isdigit():
            return int(text)
    return value


def _ds_window_summary(data_type, window):
    return {
        'kind': 'data_source',
        'data_type': data_type,
        'counts': window.get('counts'),
        'sources': window.get('sources'),
        'window_end': window.get('window_end'),
        'complete': window.get('complete'),
        'truncated': window.get('truncated'),
        'cursor': window.get('cursor'),
        'ready': window.get('ready'),
    }

def _cw_conditional_text(value):
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value, sort_keys=True, default=str)
    except (TypeError, ValueError):
        return str(value)


def _cw_conditional_contains(left_value, right_value):
    if isinstance(left_value, str):
        return str(right_value) in left_value
    if isinstance(left_value, (list, tuple, set)):
        try:
            if right_value in left_value:
                return True
        except TypeError:
            pass
        right_text = str(right_value)
        if any(_cw_conditional_text(item) == right_text for item in left_value):
            return True
    return str(right_value) in _cw_conditional_text(left_value)


def _cw_conditional_matches_regex(left_value, right_value):
    return re.search(str(right_value), _cw_conditional_text(left_value)) is not None


def _cw_conditional_eval(left_value, right_value, *, operator):
    if left_value is None:
        raise ValueError("Conditional node requires 'left_value' in input mapping")
    if right_value is None:
        raise ValueError("Conditional node requires 'right_value' in input mapping")
    if operator == "equal":
        return left_value == right_value
    if operator == "not_equal":
        return left_value != right_value
    if operator == "greater_than":
        return float(left_value) > float(right_value)
    if operator == "less_than":
        return float(left_value) < float(right_value)
    if operator == "greater_than_or_equal":
        return float(left_value) >= float(right_value)
    if operator == "less_than_or_equal":
        return float(left_value) <= float(right_value)
    if operator == "contains":
        return _cw_conditional_contains(left_value, right_value)
    if operator == "not_contains":
        return not _cw_conditional_contains(left_value, right_value)
    if operator == "matches_regex":
        return _cw_conditional_matches_regex(left_value, right_value)
    if operator == "not_matches_regex":
        return not _cw_conditional_matches_regex(left_value, right_value)
    raise ValueError(f"Unsupported operator: {operator}")


import json as _cw_expr_json
import re as _cw_expr_re
_CW_EXPR_REF = _cw_expr_re.compile('\\{([a-f0-9\\-]+)\\.([a-zA-Z_][a-zA-Z0-9_.\\-]*)\\}')

def _cw_expr_lookup_path(data, path):
    if isinstance(data, dict) and path in data:
        return data[path]
    current = data
    for part in path.split('.'):
        if isinstance(current, dict):
            current = current.get(part)
        elif isinstance(current, list) and _cw_expr_re.fullmatch('0|-?[1-9][0-9]*', part):
            index = int(part)
            current = current[index] if -len(current) <= index < len(current) else None
        else:
            return None
    return current

def _cw_expr_coerce_to_kind(value, kind):
    if kind not in ('object', 'array') or not isinstance(value, str):
        return value
    try:
        parsed = _cw_expr_json.loads(value)
    except (ValueError, TypeError):
        return value
    return parsed if isinstance(parsed, dict if kind == 'object' else list) else value

def _cw_expr_resolve_expression(expression, lookup_node, *, return_value=False, on_unresolved=None):

    def value_of(match):
        node_uuid, path = (match.group(1), match.group(2))
        node_output = lookup_node(node_uuid)
        value = None if node_output is None else _cw_expr_lookup_path(node_output, path)
        if value is None and on_unresolved is not None:
            on_unresolved(node_uuid, path, node_output)
        return value
    single = _CW_EXPR_REF.fullmatch(expression.strip())
    if return_value and single:
        value = value_of(single)
        if value is None:
            raise ValueError(f"Could not resolve expression '{expression}'. Node or path not found in execution context.")
        return value

    def substitute(match):
        value = value_of(match)
        if value is None:
            return match.group(0)
        if isinstance(value, dict | list):
            return _cw_expr_json.dumps(value)
        return str(value)
    return _CW_EXPR_REF.sub(substitute, expression)


def _cw_expr_resolve(expression, node_outputs, kind=None):
    if not isinstance(expression, str):
        return expression
    value = _cw_expr_resolve_expression(
        expression, node_outputs.get, return_value=True
    )
    return _cw_expr_coerce_to_kind(value, kind)



def run(client: Cyberwave | None = None) -> None:
    client = client or getattr(_cw_builtins, "cw", None) or globals().get("cw") or Cyberwave()
    client.use_data_bus_for(TWIN_UUID)
    _cw_log_debug('Workflow hook run: workflow=%s twin=%s channel=%s sensor=%s metadata=%s', WORKFLOW_UUID, TWIN_UUID, getattr(ctx, 'channel', None), getattr(ctx, 'sensor_name', None), _cw_json_safe(getattr(ctx, 'metadata', None) or {}),)
    if not client.mqtt.connected:
        client.mqtt.connect()
    twin = client.twin(twin_id=TWIN_UUID)
    _cw_execution_uuid = str(_cw_uuid.uuid4())
    if client.workflow_executions.is_canceled(_cw_execution_uuid):
        return
    _cw_reporter = _CwWorkflowReporter('3edeebf6-ef66-4e10-8e16-83de691cd9bf')
    _cw_trigger_output = {}
    with _cw_node_scope(_cw_reporter, '3edeebf6-ef66-4e10-8e16-83de691cd9bf', input_data=_cw_json_safe([_cw_trigger_output]), activation_index=0, caller_uuid=None):
        _cw_reporter.node_finished('3edeebf6-ef66-4e10-8e16-83de691cd9bf', output_data=_cw_json_safe([_cw_trigger_output]), activation_index=0, caller_uuid=None)

    try:
        _sjc_2f684fc0c96b413a8aac79776ef397c8_input: dict = {}
        _sjc_2f684fc0c96b413a8aac79776ef397c8_input.update(_node_outputs.get('3edeebf6-ef66-4e10-8e16-83de691cd9bf') or {})
        _sjc_2f684fc0c96b413a8aac79776ef397c8_config = _cw_sjc_resolve_config({'pose_name': 'observe', 'positions': {'_1': 0, '_2': -0.818, '_3': 0.585, '_4': 1.104, '_5': 0, '_6': 0}, 'twin_uuid': 'b5393cdc-80ef-4460-8dcc-244897bd2701', 'input_mappings': {'positions': {'mode': 'value', 'value': {'_1': 0, '_2': -0.818, '_3': 0.585, '_4': 1.104, '_5': 0, '_6': 0}, 'origin': 'parameter'}}}, _sjc_2f684fc0c96b413a8aac79776ef397c8_input)
        with _cw_node_scope(_cw_reporter, '2f684fc0-c96b-413a-8aac-79776ef397c8', input_data=_cw_json_safe([_sjc_2f684fc0c96b413a8aac79776ef397c8_input]), activation_index=0, caller_uuid=None):
            # Send Pose (node=2f684fc0-c96b-413a-8aac-79776ef397c8)
            _sjc_2f684fc0c96b413a8aac79776ef397c8_positions, _sjc_2f684fc0c96b413a8aac79776ef397c8_velocities, _sjc_2f684fc0c96b413a8aac79776ef397c8_efforts, _sjc_2f684fc0c96b413a8aac79776ef397c8_accelerations = _cw_sjc_resolve_channels(
                {'_1': 0.0, '_2': -0.818, '_3': 0.585, '_4': 1.104, '_5': 0.0, '_6': 0.0},
                {},
                {},
                {},
                _sjc_2f684fc0c96b413a8aac79776ef397c8_config,
                None,
                None,
                None,
                None,
                None,
                ['_1', '_2', '_3', '_4', '_5', '_6'],
            )
            _sjc_2f684fc0c96b413a8aac79776ef397c8_payload = _cw_sjc_build_payload(_sjc_2f684fc0c96b413a8aac79776ef397c8_positions, _sjc_2f684fc0c96b413a8aac79776ef397c8_velocities, _sjc_2f684fc0c96b413a8aac79776ef397c8_efforts, _sjc_2f684fc0c96b413a8aac79776ef397c8_accelerations, 'sim_tele')
            _sjc_2f684fc0c96b413a8aac79776ef397c8_topic = f'{client.mqtt.topic_prefix}cyberwave/joint/b5393cdc-80ef-4460-8dcc-244897bd2701/update'
            _sjc_2f684fc0c96b413a8aac79776ef397c8_sent = False
            try:
                if client.mqtt.publish(_sjc_2f684fc0c96b413a8aac79776ef397c8_topic, _sjc_2f684fc0c96b413a8aac79776ef397c8_payload, qos=1) is False:
                    raise RuntimeError('MQTT client did not accept the command')
                _sjc_2f684fc0c96b413a8aac79776ef397c8_sent = True
            except Exception as _sjc_publish_err:
                _logging.getLogger(__name__).error(
                    'Send Pose publish failed for topic %s: %s',
                    _sjc_2f684fc0c96b413a8aac79776ef397c8_topic,
                    _sjc_publish_err,
                    exc_info=True,
                )
                raise RuntimeError(
                    'The pose could not be sent to the robot — publishing to '
                    'the message broker failed. Check that the edge node is '
                    'connected to the broker, then trigger the workflow again.'
                ) from _sjc_publish_err
            _sjc_2f684fc0c96b413a8aac79776ef397c8_output = {
                'twin_uuid': 'b5393cdc-80ef-4460-8dcc-244897bd2701',
                'positions': _sjc_2f684fc0c96b413a8aac79776ef397c8_positions,
                'velocities': _sjc_2f684fc0c96b413a8aac79776ef397c8_velocities,
                'efforts': _sjc_2f684fc0c96b413a8aac79776ef397c8_efforts,
                'accelerations': _sjc_2f684fc0c96b413a8aac79776ef397c8_accelerations,
                'pose_name': 'observe',
                'sent': _sjc_2f684fc0c96b413a8aac79776ef397c8_sent,
                'topic': _sjc_2f684fc0c96b413a8aac79776ef397c8_topic,
            }
            _node_outputs['2f684fc0-c96b-413a-8aac-79776ef397c8'] = _sjc_2f684fc0c96b413a8aac79776ef397c8_output

            _cw_reporter.node_finished('2f684fc0-c96b-413a-8aac-79776ef397c8', output_data=_cw_json_safe([_sjc_2f684fc0c96b413a8aac79776ef397c8_output]), activation_index=0, caller_uuid=None)
        _tm_44793346a82247b2ab7071325b703efd_input: dict = {}
        _tm_44793346a82247b2ab7071325b703efd_input.update(_node_outputs.get('2f684fc0-c96b-413a-8aac-79776ef397c8') or {})
        _tm_44793346a82247b2ab7071325b703efd_input['duration'] = '2'
        _tm_44793346a82247b2ab7071325b703efd_input.setdefault('time_unit', 'seconds')
        _tm_44793346a82247b2ab7071325b703efd_input.setdefault('duration', 1.0)
        with _cw_node_scope(_cw_reporter, '44793346-a822-47b2-ab70-71325b703efd', input_data=_cw_json_safe([_tm_44793346a82247b2ab7071325b703efd_input]), activation_index=0, caller_uuid=None):
            # Timer (node=44793346-a822-47b2-ab70-71325b703efd)
            _tm_44793346a82247b2ab7071325b703efd_unit = _tm_44793346a82247b2ab7071325b703efd_input.get('time_unit') or 'seconds'
            _tm_44793346a82247b2ab7071325b703efd_duration = _tm_44793346a82247b2ab7071325b703efd_input.get('duration')
            if _tm_44793346a82247b2ab7071325b703efd_duration is None:
                _tm_44793346a82247b2ab7071325b703efd_duration = 1.0
            if _tm_44793346a82247b2ab7071325b703efd_unit not in ('minutes', 'seconds'):
                raise ValueError("Timer node 44793346-a822-47b2-ab70-71325b703efd: time_unit must be one of ['minutes', 'seconds'], got " + repr(_tm_44793346a82247b2ab7071325b703efd_unit))
            if isinstance(_tm_44793346a82247b2ab7071325b703efd_duration, bool) or not isinstance(_tm_44793346a82247b2ab7071325b703efd_duration, (int, float, str)):
                raise ValueError('Timer node 44793346-a822-47b2-ab70-71325b703efd: duration must be a non-negative number, got ' + repr(_tm_44793346a82247b2ab7071325b703efd_duration))
            try:
                _tm_44793346a82247b2ab7071325b703efd_duration = float(_tm_44793346a82247b2ab7071325b703efd_duration)
            except ValueError:
                raise ValueError('Timer node 44793346-a822-47b2-ab70-71325b703efd: duration must be a non-negative number, got ' + repr(_tm_44793346a82247b2ab7071325b703efd_duration))
            if _tm_44793346a82247b2ab7071325b703efd_duration < 0:
                raise ValueError('Timer node 44793346-a822-47b2-ab70-71325b703efd: duration must be non-negative, got ' + repr(_tm_44793346a82247b2ab7071325b703efd_duration))
            _tm_44793346a82247b2ab7071325b703efd_seconds = _tm_44793346a82247b2ab7071325b703efd_duration * (60 if _tm_44793346a82247b2ab7071325b703efd_unit == 'minutes' else 1)
            if _tm_44793346a82247b2ab7071325b703efd_seconds > 86400:
                raise ValueError('Timer node 44793346-a822-47b2-ab70-71325b703efd: duration resolves to ' + repr(_tm_44793346a82247b2ab7071325b703efd_seconds) + 's which exceeds the maximum of 86400s')
            _cw_time.sleep(_tm_44793346a82247b2ab7071325b703efd_seconds)
            _tm_44793346a82247b2ab7071325b703efd_output = {
                'waited_seconds': _tm_44793346a82247b2ab7071325b703efd_seconds,
                'duration': _tm_44793346a82247b2ab7071325b703efd_duration,
                'time_unit': _tm_44793346a82247b2ab7071325b703efd_unit,
                'elapsed': True,
            }
            _node_outputs['44793346-a822-47b2-ab70-71325b703efd'] = _tm_44793346a82247b2ab7071325b703efd_output

            _cw_reporter.node_finished('44793346-a822-47b2-ab70-71325b703efd', output_data=_cw_json_safe([_tm_44793346a82247b2ab7071325b703efd_output]), activation_index=0, caller_uuid=None)
        _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_input: dict = {}
        _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_input.update(_node_outputs.get('44793346-a822-47b2-ab70-71325b703efd') or {})
        _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_input['data_type'] = 'twin_image'
        _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_input['twin_uuid'] = 'a66dba19-30ca-4269-a5b7-e90223152ca7'
        _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_input.setdefault('data_type', 'image')
        _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_input.setdefault('frame_source', 'zenoh')
        with _cw_node_scope(_cw_reporter, '6a3c707e-0dfd-4f26-8875-2f8b41c2ca9b', input_data=_cw_json_safe([_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_input]), activation_index=0, caller_uuid=None):
            # Data Source (node=6a3c707e-0dfd-4f26-8875-2f8b41c2ca9b)
            _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window: dict = {}
            _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window['data_type'] = 'twin_image'
            _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window['twin_uuid'] = 'a66dba19-30ca-4269-a5b7-e90223152ca7'
            if _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('data_type') in ['dataset_window', 'metrics_window']:
                _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_data_type = _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window['data_type']
            else:
                _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_data_type = _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_input.get('data_type') or 'image'
                if _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_data_type in ['dataset_window', 'metrics_window']:
                    _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window = {**_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_input, **_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window}
            _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_frame_source = _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_input.get('frame_source') or 'zenoh'
            if _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_data_type == 'image':
                _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_url = _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_input.get('image_url')
                if not _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_url:
                    raise ValueError('Data Source node 6a3c707e-0dfd-4f26-8875-2f8b41c2ca9b with data_type=\'image\' requires image_url in input mapping')
                _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_bytes = _ds_fetch_image_bytes(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_url)
                _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_output = {
                    'image_url': _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_url,
                    'image_bytes': _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_bytes,
                    'sensor_uuid': _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_input.get('sensor_uuid'),
                    'timestamp': _ds_dt.datetime.now(_ds_dt.timezone.utc).isoformat(),
                    '_source_summary': {
                        'kind': 'data_source',
                        'data_type': 'image',
                        'image_url': (_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_url[:240] + '...') if isinstance(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_url, str) and len(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_url) > 240 else _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_url,
                        'image_bytes_len': len(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_bytes) if _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_bytes is not None else 0,
                    },
                }
            elif _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_data_type == 'twin_image':
                if _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_frame_source == 'api':
                    _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_bytes = twin.get_frame('bytes', source='cloud')
                    if _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_bytes is None:
                        raise ValueError('Data Source node 6a3c707e-0dfd-4f26-8875-2f8b41c2ca9b with data_type=\'twin_image\' frame_source=\'api\' got no frame from the platform API')
                    _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_now = _ds_dt.datetime.now(_ds_dt.timezone.utc)
                    _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_ts = _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_now.timestamp()
                    _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_output = {
                        'image_bytes': _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_bytes,
                        'frame': _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_bytes,
                        'frame_ts': _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_ts,
                        'image_url': None,
                        'sensor_uuid': _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_input.get('sensor_uuid'),
                        'timestamp': _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_now.isoformat(),
                        '_source_summary': {
                            'kind': 'data_source',
                            'data_type': 'twin_image',
                            'frame_source': 'api',
                            'twin_uuid': 'b5393cdc-80ef-4460-8dcc-244897bd2701',
                            'frame_ts': _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_ts,
                        },
                    }
                else:
                    _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_sample = client.data.latest('frames', timeout_s=2.0, raw=True, twin_uuid=TWIN_UUID)
                    if _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_sample is None:
                        raise ValueError('Data Source node 6a3c707e-0dfd-4f26-8875-2f8b41c2ca9b with data_type=\'twin_image\' found no frame on the edge data bus')
                    _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_decoded, _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_ts = decode_sample_payload(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_sample)
                    _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_output = {
                        'image_bytes': _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_decoded,
                        'frame': _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_decoded,
                        'frame_ts': _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_ts,
                        'image_url': None,
                        'sensor_uuid': _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_input.get('sensor_uuid'),
                        'timestamp': _ds_dt.datetime.now(_ds_dt.timezone.utc).isoformat(),
                        '_source_summary': {
                            'kind': 'data_source',
                            'data_type': 'twin_image',
                            'frame_source': 'zenoh',
                            'twin_uuid': 'b5393cdc-80ef-4460-8dcc-244897bd2701',
                            'frame_ts': _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_ts,
                        },
                    }
            elif _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_data_type == 'twin_depth':
                if _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_frame_source == 'mqtt':
                    _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_depth_handle = _ds_resolve_depth_handle(twin, node_uuid='6a3c707e-0dfd-4f26-8875-2f8b41c2ca9b')
                    _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_decoded = _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_depth_handle.get_frame(source='mqtt', raw=True)
                    _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_ts = _ds_dt.datetime.now(_ds_dt.timezone.utc).timestamp()
                else:
                    _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_sample = client.data.latest('depth', timeout_s=2.0, raw=True, twin_uuid=TWIN_UUID)
                    if _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_sample is None:
                        raise ValueError('Data Source node 6a3c707e-0dfd-4f26-8875-2f8b41c2ca9b with data_type=\'twin_depth\' found no depth sample on the edge data bus')
                    _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_decoded, _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_ts = decode_sample_payload(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_sample, content_hint='numpy')
                    if isinstance(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_decoded, dict) and _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_decoded.get('depth_binary'):
                        import base64 as _ds_depth_b64
                        import numpy as _ds_depth_np
                        _ds_depth_raw = _ds_depth_b64.b64decode(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_decoded['depth_binary'])
                        _ds_depth_width = int(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_decoded.get('width') or 0)
                        _ds_depth_height = int(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_decoded.get('height') or 0)
                        _ds_depth_dtype = str(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_decoded.get('dtype') or 'uint16')
                        _ds_depth_arr = _ds_depth_np.frombuffer(
                            _ds_depth_raw, dtype=_ds_depth_np.dtype(_ds_depth_dtype)
                        )
                        if _ds_depth_height > 0 and _ds_depth_width > 0:
                            _ds_depth_arr = _ds_depth_arr.reshape(
                                _ds_depth_height, _ds_depth_width
                            )
                        _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_decoded = _ds_depth_arr
                if hasattr(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_decoded, 'dtype'):
                    import numpy as _ds_depth_np2
                    if _ds_depth_np2.issubdtype(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_decoded.dtype, _ds_depth_np2.floating):
                        _ds_depth_m = _ds_depth_np2.nan_to_num(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_decoded, nan=0.0, posinf=0.0, neginf=0.0)
                        _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_decoded = _ds_depth_np2.clip(_ds_depth_m * 1000.0, 0.0, 65535.0).astype(_ds_depth_np2.uint16)
                _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_output = {
                    'depth_mm': _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_decoded,
                    'depth_ts': _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_ts,
                    'sensor_uuid': _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_input.get('sensor_uuid'),
                    'timestamp': _ds_dt.datetime.now(_ds_dt.timezone.utc).isoformat(),
                    '_source_summary': {
                        'kind': 'data_source',
                        'data_type': 'twin_depth',
                        'frame_source': _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_frame_source,
                        'twin_uuid': 'b5393cdc-80ef-4460-8dcc-244897bd2701',
                        'depth_ts': _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_ts,
                    },
                }
            elif _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_data_type == 'metrics_window':
                _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_output = dict(client.twins.metrics_window(
                    _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('sensor_uuid') or _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('twin_uuid') or TWIN_UUID,
                    _ds_window_names(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('metrics')),
                    window_readings=_ds_window_int(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('window_readings')),
                    window_duration=_ds_window_int(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('window_duration')),
                    max_age_seconds=_ds_window_int(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('max_age_seconds')),
                    read=_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('read') or 'last_n',
                    min_new_readings=_ds_window_int(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('min_new_readings')),
                    node_uuid='6a3c707e-0dfd-4f26-8875-2f8b41c2ca9b',
                    execution_uuid=_cw_execution_uuid,
                    activation_index=int(locals().get('_cw_activation_index', 0)),
                    **({'metric_select': _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('metric_select'), 'metric_type': _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('metric_type')} if (_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('metric_select') or 'pick') != 'pick' else {}),
                    mode='simulation',
                ))
                _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_output['timestamp'] = _ds_dt.datetime.now(_ds_dt.timezone.utc).isoformat()
                _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_output['_source_summary'] = _ds_window_summary('metrics_window', _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_output)
            elif _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_data_type == 'dataset_window':
                _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_filter = _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('filter') or {}
                _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_by_filter = _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('select_by') == 'filter'
                _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_output = dict(client.datasets.window(
                    _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('dataset_uuid'),
                    None if _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_by_filter else _ds_window_names(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('channels')),
                    signal=_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_filter.get('signal') if _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_by_filter else None,
                    thing=_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_filter.get('thing') if _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_by_filter else None,
                    type=_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_filter.get('type') if _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_by_filter else None,
                    q=_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_filter.get('q') if _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_by_filter else None,
                    range=_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('range') or 'last_n',
                    window_readings=_ds_window_int(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('window_readings')),
                    window_duration=_ds_window_int(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('window_duration')),
                    max_age_seconds=_ds_window_int(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('max_age_seconds')),
                    start=_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('start') or None,
                    end=_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('end') or None,
                    step_seconds=_ds_window_int(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('step_seconds')),
                    start_at=_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('start_at') or None,
                    at_end=_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_window.get('at_end') or None,
                    node_uuid='6a3c707e-0dfd-4f26-8875-2f8b41c2ca9b',
                    execution_uuid=_cw_execution_uuid,
                    activation_index=int(locals().get('_cw_activation_index', 0)),
                ))
                _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_output['timestamp'] = _ds_dt.datetime.now(_ds_dt.timezone.utc).isoformat()
                _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_output['_source_summary'] = _ds_window_summary('dataset_window', _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_output)
            else:
                raise ValueError('Data Source node 6a3c707e-0dfd-4f26-8875-2f8b41c2ca9b unsupported data_type ' + repr(_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_data_type) + ' on edge (supported: image, twin_image, twin_depth, metrics_window, dataset_window)')
            _node_outputs['6a3c707e-0dfd-4f26-8875-2f8b41c2ca9b'] = _ds_6a3c707e0dfd4f2688752f8b41c2ca9b_output

            _cw_reporter.node_finished('6a3c707e-0dfd-4f26-8875-2f8b41c2ca9b', output_data=_cw_json_safe([_ds_6a3c707e0dfd4f2688752f8b41c2ca9b_output]), activation_index=0, caller_uuid=None)
        _cond_427d3eecd46f4cf585d36d3f9a0d7b1b_input: dict = {}
        _cond_427d3eecd46f4cf585d36d3f9a0d7b1b_input.update(_node_outputs.get('a323713e-d11b-4054-ae25-d333049e5d25') or {})
        _cond_427d3eecd46f4cf585d36d3f9a0d7b1b_input['left_value'] = (_node_outputs.get('a323713e-d11b-4054-ae25-d333049e5d25') or {}).get('result')
        _cond_427d3eecd46f4cf585d36d3f9a0d7b1b_input['right_value'] = 'True'
        _cond_427d3eecd46f4cf585d36d3f9a0d7b1b_left = _cond_427d3eecd46f4cf585d36d3f9a0d7b1b_input.get('left_value')
        _cond_427d3eecd46f4cf585d36d3f9a0d7b1b_right = _cond_427d3eecd46f4cf585d36d3f9a0d7b1b_input.get('right_value')
        with _cw_node_scope(_cw_reporter, '427d3eec-d46f-4cf5-85d3-6d3f9a0d7b1b', input_data=_cw_json_safe([_cond_427d3eecd46f4cf585d36d3f9a0d7b1b_input]), activation_index=0, caller_uuid=None):
            # Conditional (node=427d3eec-d46f-4cf5-85d3-6d3f9a0d7b1b)
            _cond_427d3eecd46f4cf585d36d3f9a0d7b1b_result = _cw_conditional_eval(_cond_427d3eecd46f4cf585d36d3f9a0d7b1b_left, _cond_427d3eecd46f4cf585d36d3f9a0d7b1b_right, operator='equal')
            _cond_427d3eecd46f4cf585d36d3f9a0d7b1b_output = {
                'condition_met': _cond_427d3eecd46f4cf585d36d3f9a0d7b1b_result,
                'left_value': _cond_427d3eecd46f4cf585d36d3f9a0d7b1b_left,
                'right_value': _cond_427d3eecd46f4cf585d36d3f9a0d7b1b_right,
                'operator': 'equal',
                '_source_summary': {
                    'kind': 'conditional',
                    'operator': 'equal',
                    'condition_met': _cond_427d3eecd46f4cf585d36d3f9a0d7b1b_result,
                },
            }
            _node_outputs['427d3eec-d46f-4cf5-85d3-6d3f9a0d7b1b'] = _cond_427d3eecd46f4cf585d36d3f9a0d7b1b_output

            _cw_reporter.node_finished('427d3eec-d46f-4cf5-85d3-6d3f9a0d7b1b', output_data=_cw_json_safe([_cond_427d3eecd46f4cf585d36d3f9a0d7b1b_output]), activation_index=0, caller_uuid=None)
        _cw_gate_427d3eec = bool((_node_outputs.get('427d3eec-d46f-4cf5-85d3-6d3f9a0d7b1b') or {}).get('condition_met'))
        _cond_bc0334bdfc02434ebb8028db86fea94d_input: dict = {}
        _cond_bc0334bdfc02434ebb8028db86fea94d_input.update(_node_outputs.get('a323713e-d11b-4054-ae25-d333049e5d25') or {})
        _cond_bc0334bdfc02434ebb8028db86fea94d_input['left_value'] = 'False'
        _cond_bc0334bdfc02434ebb8028db86fea94d_input['right_value'] = (_node_outputs.get('a323713e-d11b-4054-ae25-d333049e5d25') or {}).get('result')
        _cond_bc0334bdfc02434ebb8028db86fea94d_left = _cond_bc0334bdfc02434ebb8028db86fea94d_input.get('left_value')
        _cond_bc0334bdfc02434ebb8028db86fea94d_right = _cond_bc0334bdfc02434ebb8028db86fea94d_input.get('right_value')
        with _cw_node_scope(_cw_reporter, 'bc0334bd-fc02-434e-bb80-28db86fea94d', input_data=_cw_json_safe([_cond_bc0334bdfc02434ebb8028db86fea94d_input]), activation_index=0, caller_uuid=None):
            # Conditional 2 (node=bc0334bd-fc02-434e-bb80-28db86fea94d)
            _cond_bc0334bdfc02434ebb8028db86fea94d_result = _cw_conditional_eval(_cond_bc0334bdfc02434ebb8028db86fea94d_left, _cond_bc0334bdfc02434ebb8028db86fea94d_right, operator='equal')
            _cond_bc0334bdfc02434ebb8028db86fea94d_output = {
                'condition_met': _cond_bc0334bdfc02434ebb8028db86fea94d_result,
                'left_value': _cond_bc0334bdfc02434ebb8028db86fea94d_left,
                'right_value': _cond_bc0334bdfc02434ebb8028db86fea94d_right,
                'operator': 'equal',
                '_source_summary': {
                    'kind': 'conditional',
                    'operator': 'equal',
                    'condition_met': _cond_bc0334bdfc02434ebb8028db86fea94d_result,
                },
            }
            _node_outputs['bc0334bd-fc02-434e-bb80-28db86fea94d'] = _cond_bc0334bdfc02434ebb8028db86fea94d_output

            _cw_reporter.node_finished('bc0334bd-fc02-434e-bb80-28db86fea94d', output_data=_cw_json_safe([_cond_bc0334bdfc02434ebb8028db86fea94d_output]), activation_index=0, caller_uuid=None)
        _cw_gate_bc0334bd = bool((_node_outputs.get('bc0334bd-fc02-434e-bb80-28db86fea94d') or {}).get('condition_met'))
        _cw_reporter.finished(status="success")
    except _CwCancelledError:
        _cw_reporter.finished(status="canceled")
    except Exception as _cw_err:
        _cw_reporter.finished(status="error", error_message=str(_cw_err))
        raise
    finally:
        if (CYBERWAVE_LOG_ERRORS and _cw_reporter.has_error) or (CYBERWAVE_LOG and _cw_reporter.should_publish):
            _cw_platform_reporter = client.workflow_executions.start(
                workflow_uuid=WORKFLOW_UUID,
                execution_uuid=_cw_execution_uuid,
                source_type="edge",
            )
            _cw_reporter.flush_to(_cw_platform_reporter)


if __name__ == "__main__":
    run()
