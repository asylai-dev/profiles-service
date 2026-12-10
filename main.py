from fastapi import FastAPI, Request, HTTPException
from pathlib import Path
from starlette.datastructures import UploadFile
import base64
import binascii
from fastapi.responses import StreamingResponse
import csv
import io

app = FastAPI()
users = []
avatar_folder = Path("avatars")
avatar_folder.mkdir(exist_ok=True)

MAX_SIZE = 2 * 1024 * 1024


@app.post("/api/users", status_code=201)
async def create_user(request: Request):
    content_type = request.headers.get("content-type", "")
    content_type = content_type.split(";")[0].strip().lower()

    if content_type == "application/json":
        try:
            data = await request.json()
        except ValueError:
            raise HTTPException(400, "Invalid JSON")
    elif content_type == "application/x-www-form-urlencoded":
        data = await request.form()
    else:
        raise HTTPException(415, "Unsupported Content-Type")

    if not hasattr(data, "get"):
        raise HTTPException(422, "Expected an object")
    
    name = data.get("name")
    email = data.get("email")

    if not isinstance(name, str) or not 2<=len(name)<=50:
        raise HTTPException(422, "Invalid name")
    if not isinstance(email, str) or "@" not in email:
        raise HTTPException(422, "Invalid email")
    
    user = {
        "id" : len(users)+1,
        "name" : name,
        "email" : email
    }
    users.append(user)

    return user

@app.post("/api/users/{user_id}/avatar", status_code=201)
async def upload_avatar(user_id: int, request: Request):
    user = None

    for item in users:
        if item["id"] == user_id:
            user = item
            break

    if user is None:
        raise HTTPException(404, "User not found")

    content_type = request.headers.get("content-type", "")

    if not content_type.startswith("multipart/form-data"):
        raise HTTPException(415, "Unsupported Content-Type")

    async with request.form() as form:
        avatar = form.get("avatar")

        if not isinstance(avatar, UploadFile):
            raise HTTPException(422, "Avatar is required")

        data = await avatar.read(MAX_SIZE + 1)

        if len(data) > MAX_SIZE:
            raise HTTPException(413, "File is too large")

        if avatar.content_type == "image/png":
            extension = ".png"
        elif avatar.content_type == "image/jpeg":
            extension = ".jpg"
        else:
            raise HTTPException(415, "Unsupported file type")

        path = avatar_folder / f"{user_id}{extension}"
        path.write_bytes(data)

        return {
            "size": len(data),
            "type": avatar.content_type
        }

@app.post("/api/users/{user_id}/avatar-base64", status_code=201)
async def upload_avatar_base64(user_id: int, request: Request):
    user = None

    for item in users:
        if item["id"] == user_id:
            user = item
            break

    if user is None:
        raise HTTPException(404, "User not found")

    content_type = request.headers.get("content-type", "")
    content_type = content_type.split(";")[0].strip().lower()

    if content_type != "application/json":
        raise HTTPException(415, "Unsupported Content-Type")

    try:
        body = await request.json()
    except ValueError:
        raise HTTPException(400, "Invalid JSON")

    if not isinstance(body, dict):
        raise HTTPException(422, "Expected an object")

    filename = body.get("filename")
    encoded_data = body.get("data")

    if not isinstance(filename, str):
        raise HTTPException(422, "Invalid filename")

    if not isinstance(encoded_data, str):
        raise HTTPException(400, "Invalid Base64")

    try:
        data = base64.b64decode(encoded_data, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(400, "Invalid Base64")

    if len(data) > MAX_SIZE:
        raise HTTPException(413, "File is too large")

    if filename.lower().endswith(".png"):
        file_type = "image/png"
        extension = ".png"
    elif filename.lower().endswith((".jpg", ".jpeg")):
        file_type = "image/jpeg"
        extension = ".jpg"
    else:
        raise HTTPException(415, "Unsupported file type")

    path = avatar_folder / f"{user_id}{extension}"
    path.write_bytes(data)

    return {
        "size": len(data),
        "type": file_type
    }

@app.get("/api/users")
async def get_users(request: Request):
    search = request.query_params.get("search", "")
    sort = request.query_params.get("sort", "name")

    try:
        limit = int(request.query_params.get("limit", "10"))
        offset = int(request.query_params.get("offset", "0"))
    except ValueError:
        raise HTTPException(400, "Invalid limit or offset")

    if limit < 1 or limit > 100:
        raise HTTPException(400, "Invalid limit")

    if offset < 0:
        raise HTTPException(400, "Invalid offset")

    if sort not in ("name", "-name"):
        raise HTTPException(400, "Invalid sort")

    result = []

    for user in users:
        if search.lower() in user["name"].lower():
            result.append(user)

    result.sort(
        key=lambda user: user["name"].lower(),
        reverse=(sort == "-name")
    )

    total = len(result)

    return {
        "items": result[offset:offset + limit],
        "total": total
    }

@app.get("/api/users/export")
async def export_users():

    def generate():
        yield "id,name,email\r\n"

        for user in users:
            buffer = io.StringIO()
            writer = csv.writer(buffer)

            writer.writerow([
                user["id"],
                user["name"],
                user["email"]
            ])

            yield buffer.getvalue()

    return StreamingResponse(
        generate(),
        media_type="text/csv"
    )