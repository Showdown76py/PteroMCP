import pytest
import respx

from pteromcp.errors import PanelHTTPError, ReadOnlyError
from pteromcp.server import create_server

ROOT = "https://panel.example.test/api/client"


async def invoke(settings, name, **kwargs):
    tool = create_server(settings)._tool_manager.get_tool(name)
    assert tool is not None
    return await tool.fn(**kwargs)


@pytest.mark.parametrize("text", ["", '{"data": 3}\r\n', "null", "  été\n"])
@respx.mock
async def test_exact_text(settings, text):
    respx.get(f"{ROOT}/servers/abc/files/contents", params={"file": "/test"}).respond(200, text=text)
    result = await invoke(settings, "client_files_contents", server="abc", file="/test")
    assert result == {"file": "/test", "data": text}


@respx.mock
async def test_read_only_file_write(read_only_settings):
    with pytest.raises(ReadOnlyError):
        await invoke(read_only_settings, "client_files_write", server="abc", file="/test", contents="")
    assert not respx.calls


@respx.mock
async def test_file_write(settings):
    route = respx.post(f"{ROOT}/servers/abc/files/write", params={"file": "/test"}).respond(204)
    result = await invoke(settings, "client_files_write", server="abc", file="/test", contents="été")
    request = route.calls.last.request
    assert request.content == "été".encode()
    assert request.headers["Content-Type"].startswith("text/plain")
    assert request.headers["Authorization"] == "Bearer ptlc_unit_test_key"
    assert result["bytes"] == 5


@respx.mock
async def test_file_write_error(settings):
    respx.post(f"{ROOT}/servers/abc/files/write").respond(403, json={"message": "Access denied"})
    with pytest.raises(PanelHTTPError, match="Access denied"):
        await invoke(settings, "client_files_write", server="abc", file="/test", contents="")


@pytest.mark.parametrize(
    ("tool", "url"),
    [
        ("client_servers_list", ROOT),
        ("servers_list", "https://panel.example.test/api/application/servers"),
    ],
)
@respx.mock
async def test_compact_servers(settings, tool, url):
    payload = {
        "data": [{"object": "server", "attributes": {"identifier": "abc", "invocation": "private"}}],
        "meta": {"pagination": {"current_page": 2}},
    }
    respx.get(url, params={"page": 2, "per_page": 50}).respond(200, json=payload)
    assert await invoke(settings, tool, page=2) == payload
    result = await invoke(settings, tool, page=2, compact=True)
    assert result["data"][0]["attributes"] == {"identifier": "abc"}
    assert result["meta"] == payload["meta"]


@pytest.mark.parametrize(
    ("tool", "path"),
    [
        ("client_server_activity", "activity"),
        ("client_network_allocations", "network/allocations"),
    ],
)
@respx.mock
async def test_client_routes(settings, tool, path):
    route = respx.get(f"{ROOT}/servers/abc/{path}").respond(200, json={"data": []})
    assert await invoke(settings, tool, server="abc") == {"data": []}
    assert route.calls.last.request.headers["Authorization"] == "Bearer ptlc_unit_test_key"
