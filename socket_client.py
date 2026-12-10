import socket

host = "localhost"
port = 3000

with socket.create_connection((host, port)) as client:
    request = (
        "GET /api/users/export HTTP/1.1\r\n"
        "Host: localhost:3000\r\n"
        "Connection: close\r\n"
        "\r\n"
    )

    client.sendall(request.encode())

    response = client.makefile("rb")

    while True:
        line = response.readline()

        if line == b"\r\n":
            break

        if not line:
            raise EOFError("Unexpected end of headers")

        print(line.decode().strip())

    chunks = []
    count = 0

    while True:
        line = response.readline().strip()
        size = int(line, 16)

        if size == 0:
            break

        data = response.read(size)
        chunks.append(data)
        response.read(2)

        count += 1

    csv_data = b"".join(chunks).decode("utf-8")

    print("\nCSV data:")
    print(csv_data)
    print("Total chunks:", count)