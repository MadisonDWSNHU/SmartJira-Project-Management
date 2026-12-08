"""Shared error handling for production API routers."""

from __future__ import annotations

import inspect
import logging
import re
from functools import wraps
from typing import Any, Callable

import psycopg2
import requests
from fastapi import APIRouter, HTTPException

log = logging.getLogger(__name__)


def _operation_name(endpoint: Callable[..., Any]) -> str:
    """Convert an endpoint name into a readable UI operation description."""
    name = endpoint.__name__.strip("_")
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name)
    return name.replace("_", " ").lower()


def _error_message(endpoint: Callable[..., Any], category: str) -> str:
    """Build an error message"""
    operation = _operation_name(endpoint)
    if category == "database":
        return (
            f"Unable to {operation} because the database is unavailable. "
            "Please try again shortly."
        )
    if category == "upstream":
        return (
            f"Unable to {operation} because an external service did not "
            "respond successfully. Please try again shortly."
        )
    if category == "validation":
        return (
            f"Unable to {operation} because one or more request values are "
            "invalid. Please review the form and try again."
        )
    return (
        f"Unable to {operation} because the server encountered an unexpected "
        "problem. Please try again, and contact support if the problem "
        "continues."
    )


def _wrap_endpoint(endpoint: Callable[..., Any]) -> Callable[..., Any]:
    """Wrap one route endpoint while preserving its FastAPI signature."""
    if inspect.iscoroutinefunction(endpoint):

        @wraps(endpoint)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            try:
                return await endpoint(*args, **kwargs)
            except HTTPException:
                raise
            except psycopg2.Error as exc:
                log.exception("Database error in %s", endpoint.__name__)
                raise HTTPException(
                    status_code=503,
                    detail=_error_message(endpoint, "database"),
                ) from exc
            except requests.RequestException as exc:
                log.exception("Upstream error in %s", endpoint.__name__)
                raise HTTPException(
                    status_code=502,
                    detail=_error_message(endpoint, "upstream"),
                ) from exc
            except ValueError as exc:
                log.exception("Invalid value in %s", endpoint.__name__)
                raise HTTPException(
                    status_code=400,
                    detail=_error_message(endpoint, "validation"),
                ) from exc
            except Exception as exc:
                log.exception("Unexpected error in %s", endpoint.__name__)
                raise HTTPException(
                    status_code=500,
                    detail=_error_message(endpoint, "internal"),
                ) from exc

        return async_wrapper

    @wraps(endpoint)
    def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return endpoint(*args, **kwargs)
        except HTTPException:
            raise
        except psycopg2.Error as exc:
            log.exception("Database error in %s", endpoint.__name__)
            raise HTTPException(
                status_code=503,
                detail=_error_message(endpoint, "database"),
            ) from exc
        except requests.RequestException as exc:
            log.exception("Upstream error in %s", endpoint.__name__)
            raise HTTPException(
                status_code=502,
                detail=_error_message(endpoint, "upstream"),
            ) from exc
        except ValueError as exc:
            log.exception("Invalid value in %s", endpoint.__name__)
            raise HTTPException(
                status_code=400,
                detail=_error_message(endpoint, "validation"),
            ) from exc
        except Exception as exc:
            log.exception("Unexpected error in %s", endpoint.__name__)
            raise HTTPException(
                status_code=500,
                detail=_error_message(endpoint, "internal"),
            ) from exc

    return sync_wrapper


class HandledAPIRouter(APIRouter):
    """APIRouter that gives every registered endpoint consistent errors."""

    def add_api_route(
        self,
        path: str,
        endpoint: Callable[..., Any],
        **kwargs: Any,
    ) -> None:
        super().add_api_route(path, _wrap_endpoint(endpoint), **kwargs)
