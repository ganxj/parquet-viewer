from __future__ import annotations

import base64
import json
import math
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from io import BytesIO
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel


BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(title="Parquet Viewer", version="1.0.0")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


class ColumnMeta(BaseModel):
    name: str
    kind: str
    nullable: bool = True
    arrow_type: str


class ExportRequest(BaseModel):
    file_name: str = "edited.parquet"
    columns: list[ColumnMeta]
    rows: list[dict[str, Any]]


def describe_field(field: pa.Field) -> dict[str, Any]:
    field_type = field.type
    if pa.types.is_integer(field_type):
        kind = "integer"
    elif pa.types.is_floating(field_type):
        kind = "float"
    elif pa.types.is_boolean(field_type):
        kind = "boolean"
    elif pa.types.is_timestamp(field_type):
        kind = "datetime"
    elif pa.types.is_date(field_type):
        kind = "date"
    elif pa.types.is_time(field_type):
        kind = "time"
    elif pa.types.is_decimal(field_type):
        kind = "decimal"
    elif (
        pa.types.is_list(field_type)
        or pa.types.is_large_list(field_type)
        or pa.types.is_struct(field_type)
        or pa.types.is_map(field_type)
    ):
        kind = "json"
    elif pa.types.is_binary(field_type) or pa.types.is_large_binary(field_type):
        kind = "binary"
    else:
        kind = "text"

    return {
        "name": field.name,
        "kind": kind,
        "nullable": field.nullable,
        "arrow_type": str(field_type),
    }


def serialize_value(value: Any) -> Any:
    if value is None:
        return None

    if isinstance(value, float) and math.isnan(value):
        return None

    if isinstance(value, Decimal):
        return str(value)

    if isinstance(value, (datetime, date, time)):
        return value.isoformat()

    if isinstance(value, timedelta):
        return str(value)

    if isinstance(value, bytes):
        return base64.b64encode(value).decode("ascii")

    if isinstance(value, list):
        return [serialize_value(item) for item in value]

    if isinstance(value, dict):
        return {str(key): serialize_value(item) for key, item in value.items()}

    return value


def parse_value(value: Any, column: ColumnMeta) -> Any:
    if value is None:
        return None

    kind = column.kind

    if kind not in {"text", "json", "binary"} and isinstance(value, str):
        value = value.strip()
        if value == "":
            return None

    if kind == "integer":
        if isinstance(value, bool):
            raise ValueError("布尔值不能直接写入整数列")
        return int(value)

    if kind == "float":
        if isinstance(value, bool):
            raise ValueError("布尔值不能直接写入浮点列")
        return float(value)

    if kind == "boolean":
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return bool(value)
        lowered = str(value).strip().lower()
        if lowered in {"true", "1", "yes", "y"}:
            return True
        if lowered in {"false", "0", "no", "n"}:
            return False
        raise ValueError("布尔值只支持 true/false、1/0、yes/no")

    if kind == "date":
        if isinstance(value, date) and not isinstance(value, datetime):
            return value
        return date.fromisoformat(str(value))

    if kind == "datetime":
        if isinstance(value, datetime):
            return value
        text = str(value).strip().replace("Z", "+00:00")
        return datetime.fromisoformat(text)

    if kind == "time":
        if isinstance(value, time):
            return value
        return time.fromisoformat(str(value))

    if kind == "decimal":
        if isinstance(value, Decimal):
            return value
        try:
            return Decimal(str(value))
        except InvalidOperation as exc:
            raise ValueError("小数格式不正确") from exc

    if kind == "json":
        if isinstance(value, (list, dict)):
            return value
        text = str(value).strip()
        if text == "":
            return None
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError("JSON 格式不正确") from exc

    if kind == "binary":
        if isinstance(value, (bytes, bytearray)):
            return bytes(value)
        text = str(value).strip()
        if text == "":
            return None
        try:
            return base64.b64decode(text.encode("ascii"))
        except (ValueError, UnicodeEncodeError) as exc:
            raise ValueError("二进制列需要 base64 字符串") from exc

    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)

    return str(value)


def build_empty_table(columns: list[ColumnMeta]) -> pa.Table:
    type_map = {
        "integer": pa.int64(),
        "float": pa.float64(),
        "boolean": pa.bool_(),
        "date": pa.date32(),
        "datetime": pa.timestamp("us"),
        "time": pa.time64("us"),
        "decimal": pa.decimal128(38, 10),
        "binary": pa.binary(),
    }
    arrays = {
        column.name: pa.array([], type=type_map.get(column.kind, pa.string()))
        for column in columns
    }
    return pa.table(arrays)


def build_download_name(file_name: str) -> str:
    stem = Path(file_name).stem or "edited"
    safe_name = "".join(
        char for char in stem if char.isascii() and (char.isalnum() or char in {"-", "_"})
    )
    if not safe_name:
        safe_name = "edited"
    return f"{safe_name}.parquet"


@app.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/api/upload")
async def upload_parquet(file: UploadFile = File(...)) -> dict[str, Any]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="请选择 parquet 文件")

    if not file.filename.lower().endswith(".parquet"):
        raise HTTPException(status_code=400, detail="仅支持 .parquet 文件")

    payload = await file.read()
    if not payload:
        raise HTTPException(status_code=400, detail="文件内容为空")

    try:
        table = pq.read_table(BytesIO(payload))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"读取 parquet 失败: {exc}") from exc

    columns = [describe_field(field) for field in table.schema]
    rows = []
    for index, record in enumerate(table.to_pylist()):
        row = {"__row_id": index}
        for column in columns:
            row[column["name"]] = serialize_value(record.get(column["name"]))
        rows.append(row)

    return {
        "fileName": file.filename,
        "rowCount": len(rows),
        "columns": columns,
        "rows": rows,
    }


@app.post("/api/export")
async def export_parquet(payload: ExportRequest) -> StreamingResponse:
    if not payload.columns:
        raise HTTPException(status_code=400, detail="缺少列定义，无法导出")

    parsed_rows: list[dict[str, Any]] = []
    for row_number, row in enumerate(payload.rows, start=1):
        parsed_row: dict[str, Any] = {}
        for column in payload.columns:
            raw_value = row.get(column.name)
            try:
                parsed_row[column.name] = parse_value(raw_value, column)
            except ValueError as exc:
                raise HTTPException(
                    status_code=400,
                    detail=f"第 {row_number} 行的列 {column.name} 无法解析: {exc}",
                ) from exc
        parsed_rows.append(parsed_row)

    try:
        table = pa.Table.from_pylist(parsed_rows) if parsed_rows else build_empty_table(payload.columns)
        buffer = BytesIO()
        pq.write_table(table, buffer, compression="snappy")
        buffer.seek(0)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"写出 parquet 失败: {exc}") from exc

    download_name = build_download_name(payload.file_name)
    headers = {"Content-Disposition": f'attachment; filename="{download_name}"'}
    return StreamingResponse(
        buffer,
        media_type="application/octet-stream",
        headers=headers,
    )
