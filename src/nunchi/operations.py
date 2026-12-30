"""The registry of public operations and the errors they report."""

import logging
from collections.abc import Callable, Coroutine, Mapping
from dataclasses import dataclass
from enum import Enum
from typing import Any

from pydantic import BaseModel, ValidationError

from nunchi.configuration import Configuration, InvalidPathError, SelectionError, Settings
from nunchi.contract import (
    INVALID_PARAMETER,
    ConfigureParams,
    ConfigureResult,
    Problem,
    first_problem,
)
from nunchi.userfile import SaveError

log = logging.getLogger("nunchi")

INVALID_PARAMS = -32602
APPLICATION_CODES = {"invalid_input": 1001, "storage_unavailable": 1004, "cancelled": 1008}


class Effect(Enum):
    """What an operation can change."""

    NONE = "none"
    SETTINGS = "settings"


class RpcError(Exception):
    """An error reply. Keep credentials and rejected values out of every part of it."""

    def __init__(self, code: int, message: str, data: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.data = data


class OperationError(Exception):
    """A failed operation, by its stable name."""

    def __init__(self, name: str, message: str) -> None:
        super().__init__(message)
        self.name = name
        self.message = message


class ParameterError(Exception):
    """Malformed parameters that only the handler could detect."""

    def __init__(self, problem: Problem) -> None:
        super().__init__(problem.message)
        self.problem = problem


class InputError(Exception):
    """Well-formed parameters that break a rule of the operation."""

    def __init__(self, problem: Problem) -> None:
        super().__init__(problem.message)
        self.problem = problem


@dataclass(frozen=True)
class Context:
    """What a handler works with: the configuration at admission and the live settings."""

    configuration: Configuration
    settings: Settings


@dataclass(frozen=True)
class Operation[P: BaseModel, R: BaseModel]:
    name: str
    params: type[P]
    result: type[R]
    effect: Effect
    handler: Callable[[Context, P], Coroutine[Any, Any, R]]

    def parse(self, request: Mapping[str, Any]) -> P:
        """Validate the params of a request object, before any effect."""
        if "params" not in request:
            raise self._invalid("", Problem(INVALID_PARAMETER, (), "Supply params as an object."))
        params = request["params"]
        if not isinstance(params, dict):
            problem = Problem(INVALID_PARAMETER, (), "Supply params as an object, by name.")
            raise self._invalid("/params", problem)
        try:
            return self.params.model_validate(params)
        except ValidationError as error:
            raise self.invalid(first_problem(error)) from None

    def invalid(self, problem: Problem) -> RpcError:
        return self._invalid(pointer("params", *problem.location), problem)

    def _invalid(self, path: str, problem: Problem) -> RpcError:
        return RpcError(INVALID_PARAMS, problem.message, self._details(path, problem))

    def _details(self, path: str, problem: Problem) -> dict[str, Any]:
        details: dict[str, Any] = {"reason": problem.reason, "path": path}
        if self.effect is Effect.SETTINGS:
            details["settings_changed"] = False
        return details

    def refused(self, problem: Problem) -> RpcError:
        """Report well-formed input that breaks a rule, with the field to correct."""
        error = self.failed("invalid_input", problem.message)
        details = self._details(pointer("params", *problem.location), problem)
        return RpcError(error.code, error.message, {**(error.data or {}), **details})

    def failed(self, name: str, message: str) -> RpcError:
        """Report an application error against this operation."""
        return RpcError(APPLICATION_CODES[name], message, {"code": name, "part": self.name})


def pointer(*location: str | int) -> str:
    """Encode a JSON Pointer."""
    return "".join(f"/{str(part).replace('~', '~0').replace('/', '~1')}" for part in location)


async def _configure(context: Context, params: ConfigureParams) -> ConfigureResult:
    try:
        changed = await context.settings.change(params)
    except InvalidPathError as error:
        problem = Problem(INVALID_PARAMETER, ("store_path",), str(error))
        raise ParameterError(problem) from None
    except SelectionError as error:
        raise InputError(error.problem) from None
    except SaveError as error:
        log.error("The user file could not be saved: %s.", error)
        raise OperationError(
            "storage_unavailable", "The configuration file could not be written."
        ) from error
    return ConfigureResult(
        store_path=changed.store_path,
        provider=changed.provider,
        connections=dict(changed.connections),
    )


CONFIGURE = Operation(
    name="configure",
    params=ConfigureParams,
    result=ConfigureResult,
    effect=Effect.SETTINGS,
    handler=_configure,
)

OPERATIONS: Mapping[str, Operation[Any, Any]] = {
    operation.name: operation for operation in (CONFIGURE,)
}
