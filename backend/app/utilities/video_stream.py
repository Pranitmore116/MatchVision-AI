"""
HTTP 206 Partial Content byte-range streaming helper for HTML5 video playback.
Ensures Chrome, Edge, Safari, and Firefox can seek, buffer, and stream videos seamlessly.
"""
from pathlib import Path
from typing import Optional, Generator
import os
from fastapi import Request, HTTPException
from fastapi.responses import StreamingResponse


def get_range_stream(file_path: Path, start: int, length: int, chunk_size: int = 256 * 1024) -> Generator[bytes, None, None]:
    """Yield chunks of binary data between start and start + length."""
    with open(file_path, "rb") as f:
        f.seek(start)
        remaining = length
        while remaining > 0:
            bytes_to_read = min(chunk_size, remaining)
            data = f.read(bytes_to_read)
            if not data:
                break
            remaining -= len(data)
            yield data


def range_requests_response(
    file_path: Path,
    request: Request,
    media_type: str = "video/mp4",
    download: bool = False,
    filename: Optional[str] = None,
) -> StreamingResponse:
    """
    Produce a standard-compliant HTTP 206 Partial Content or 200 OK StreamingResponse
    for browser HTML5 video elements supporting timeline seeking and chunk buffering.
    Enables persistent browser caching (max-age=86400) to eliminate re-buffering upon navigation.
    """
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Video file not found.")

    stat = file_path.stat()
    file_size = stat.st_size
    etag = f'"{file_size}-{int(stat.st_mtime)}"'
    range_header = request.headers.get("range")

    # Fast 304 Not Modified if browser already has this exact file version cached
    if_none_match = request.headers.get("if-none-match")
    if if_none_match and if_none_match == etag and not range_header and not download:
        from fastapi import Response
        return Response(status_code=304, headers={"ETag": etag, "Cache-Control": "public, max-age=86400"})

    disposition = "attachment" if download else "inline"
    disposition_header = f'{disposition}; filename="{filename or file_path.name}"'
    cache_header = "public, max-age=86400, stale-while-revalidate=604800"

    # If file download requested or no range requested, return full content with Accept-Ranges
    if download or not range_header or not range_header.startswith("bytes="):
        headers = {
            "Content-Length": str(file_size),
            "Accept-Ranges": "bytes",
            "Content-Disposition": disposition_header,
            "Cache-Control": cache_header,
            "ETag": etag,
        }
        return StreamingResponse(
            get_range_stream(file_path, 0, file_size),
            status_code=200,
            headers=headers,
            media_type=media_type,
        )

    # Parse Range: bytes=start-end
    range_val = range_header.replace("bytes=", "").strip()
    parts = range_val.split("-")
    
    try:
        if parts[0] and parts[1]:
            start = int(parts[0])
            end = int(parts[1])
        elif parts[0]:
            start = int(parts[0])
            end = file_size - 1
        elif parts[1]:
            # Suffix byte range: last N bytes
            suffix_len = int(parts[1])
            start = max(0, file_size - suffix_len)
            end = file_size - 1
        else:
            start = 0
            end = file_size - 1
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid Range header format.")

    if start >= file_size or end >= file_size or start > end:
        headers = {"Content-Range": f"bytes */{file_size}"}
        raise HTTPException(status_code=416, detail="Requested range not satisfiable", headers=headers)

    content_length = end - start + 1
    headers = {
        "Content-Range": f"bytes {start}-{end}/{file_size}",
        "Accept-Ranges": "bytes",
        "Content-Length": str(content_length),
        "Content-Disposition": disposition_header,
        "Cache-Control": cache_header,
        "ETag": etag,
    }

    return StreamingResponse(
        get_range_stream(file_path, start, content_length),
        status_code=206,
        headers=headers,
        media_type=media_type,
    )
