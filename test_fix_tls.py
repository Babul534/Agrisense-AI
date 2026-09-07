import asyncio
import socket
import ssl
import struct

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

async def test():
    loop = asyncio.get_running_loop()
    print("Loop:", type(loop))

    # Connect to Neon
    sock = socket.create_connection(('ep-jolly-mode-ae32ed1p-pooler.c-2.us-east-2.aws.neon.tech', 5432), timeout=10)
    sock.sendall(struct.pack('!II', 8, 80877103))
    resp = sock.recv(1)
    assert resp == b'S'
    sock.setblocking(False)

    tr, pr = await loop.create_connection(asyncio.Protocol, sock=sock)
    print("create_connection done. tr.is_reading() =", tr.is_reading())

    # Monkeypatch loop.start_tls to ensure transport is reading!
    orig_start_tls = loop.start_tls

    async def patched_start_tls(transport, protocol, sslcontext, **kwargs):
        print("Calling patched start_tls...")
        # Ensure transport resumes reading
        if not transport.is_reading():
            transport.resume_reading()
        res = await orig_start_tls(transport, protocol, sslcontext, **kwargs)
        return res

    loop.start_tls = patched_start_tls
    try:
        new_tr = await asyncio.wait_for(
            loop.start_tls(tr, pr, ctx, server_hostname='ep-jolly-mode-ae32ed1p.c-2.us-east-2.aws.neon.tech'),
            timeout=10
        )
        print("SUCCESS! TLS HANDSHAKE COMPLETED!")
        new_tr.close()
    except Exception as e:
        print("Failed:", type(e), e)
        tr.close()

if __name__ == "__main__":
    asyncio.run(test())
