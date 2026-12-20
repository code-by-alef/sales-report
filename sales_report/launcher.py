import argparse
import socket
import threading
import webbrowser

import httpx
import uvicorn


def run(*, check: bool) -> int:
    stop = threading.Event()
    passed = False
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        address = f"http://127.0.0.1:{port}/"
        server = uvicorn.Server(uvicorn.Config("sales_report.app:app", host="127.0.0.1", port=port, access_log=False))

        def on_start():
            nonlocal passed
            while not server.started:
                if stop.wait(0.05):
                    return
            if not check:
                print(f"Relatorio de Vendas: {address} (Ctrl+C para encerrar)", flush=True)
                webbrowser.open(address)
                return
            try:
                with httpx.Client(base_url=address, timeout=8, trust_env=False) as client:
                    page = client.get("/")
                    export = client.get("/exportar")
                passed = (page.status_code == 200 and "Resumo de vendas" in page.text
                          and export.status_code == 200 and export.content.startswith(b"PK"))
                if passed:
                    print("SalesReport launcher check passed.", flush=True)
            except httpx.RequestError as error:
                print(f"SalesReport launcher check failed: {error}", flush=True)
            finally:
                server.should_exit = True

        worker = threading.Thread(target=on_start, daemon=True)
        worker.start()
        try:
            server.run(sockets=[listener])
        except KeyboardInterrupt:
            return int(check)
        finally:
            stop.set()
            if check:
                worker.join(timeout=18)
    return int(not server.started or (check and not passed))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Start Sales Report locally.")
    parser.add_argument("--check", action="store_true", help="Verify the page and PowerPoint export without a browser")
    raise SystemExit(run(check=parser.parse_args().check))
