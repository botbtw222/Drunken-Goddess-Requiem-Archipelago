#include "websocket.hpp"
#include "log.hpp"
#include <vector>

#pragma comment(lib, "winhttp.lib")

namespace dgr
{
    static std::string win_error(DWORD code)
    {
        char* msg = nullptr;
        DWORD n = FormatMessageA(FORMAT_MESSAGE_ALLOCATE_BUFFER | FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_FROM_HMODULE | FORMAT_MESSAGE_IGNORE_INSERTS,
                                 GetModuleHandleA("winhttp.dll"), code, 0, (LPSTR)&msg, 0, nullptr);
        std::string s = n && msg ? std::string(msg, n) : "";
        if (msg) LocalFree(msg);
        while (!s.empty() && (s.back() == '\r' || s.back() == '\n' || s.back() == ' ')) s.pop_back();
        char buf[64];
        std::snprintf(buf, sizeof buf, " (error %lu)", code);
        return s + buf;
    }

    Endpoint parse_endpoint(const std::string& address)
    {
        Endpoint ep;
        std::string a = address;
        while (!a.empty() && (a.back() == ' ' || a.back() == '/')) a.pop_back();
        while (!a.empty() && a.front() == ' ') a.erase(a.begin());
        if (a.rfind("wss://", 0) == 0) { ep.scheme = 1; a = a.substr(6); }
        else if (a.rfind("ws://", 0) == 0) { ep.scheme = 2; a = a.substr(5); }
        auto colon = a.rfind(':');
        if (colon != std::string::npos && colon + 1 < a.size())
        {
            int p = std::atoi(a.c_str() + colon + 1);
            if (p > 0 && p < 65536) { ep.port = (unsigned short)p; a = a.substr(0, colon); }
        }
        ep.host.assign(a.begin(), a.end());
        return ep;
    }

    bool WebSocket::connect(const std::wstring& host, unsigned short port, bool secure, std::string& err)
    {
        close();
        session_ = WinHttpOpen(L"DrunkenGoddessRefluxAP/0.2", WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY, WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
        if (!session_) { err = "WinHttpOpen: " + win_error(GetLastError()); return false; }
        WinHttpSetTimeouts(session_, 10000, 10000, 15000, 0);
        DWORD keepalive = 30000;
        WinHttpSetOption(session_, WINHTTP_OPTION_WEB_SOCKET_KEEPALIVE_INTERVAL, &keepalive, sizeof keepalive);

        connect_ = WinHttpConnect(session_, host.c_str(), port, 0);
        if (!connect_) { err = "WinHttpConnect: " + win_error(GetLastError()); release(); return false; }

        request_ = WinHttpOpenRequest(connect_, L"GET", L"/", nullptr, WINHTTP_NO_REFERER, WINHTTP_DEFAULT_ACCEPT_TYPES, secure ? WINHTTP_FLAG_SECURE : 0);
        if (!request_) { err = "WinHttpOpenRequest: " + win_error(GetLastError()); release(); return false; }

        if (!WinHttpSetOption(request_, WINHTTP_OPTION_UPGRADE_TO_WEB_SOCKET, nullptr, 0))
        { err = "upgrade option: " + win_error(GetLastError()); release(); return false; }

        if (!WinHttpSendRequest(request_, WINHTTP_NO_ADDITIONAL_HEADERS, 0, nullptr, 0, 0, 0))
        { err = "connect failed: " + win_error(GetLastError()); release(); return false; }
        if (!WinHttpReceiveResponse(request_, nullptr))
        { err = "no handshake response: " + win_error(GetLastError()); release(); return false; }

        DWORD status = 0, size = sizeof status;
        WinHttpQueryHeaders(request_, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER, WINHTTP_HEADER_NAME_BY_INDEX, &status, &size, WINHTTP_NO_HEADER_INDEX);
        if (status != 101)
        {
            char buf[96];
            std::snprintf(buf, sizeof buf, "server answered HTTP %lu instead of a WebSocket upgrade", status);
            err = buf;
            release();
            return false;
        }

        ws_ = WinHttpWebSocketCompleteUpgrade(request_, 0);
        if (!ws_) { err = "WebSocket upgrade: " + win_error(GetLastError()); release(); return false; }
        WinHttpCloseHandle(request_);
        request_ = nullptr;
        return true;
    }

    bool WebSocket::send_text(const std::string& text)
    {
        std::lock_guard<std::mutex> g(send_mutex_);
        if (!ws_) return false;
        DWORD r = WinHttpWebSocketSend(ws_, WINHTTP_WEB_SOCKET_UTF8_MESSAGE_BUFFER_TYPE, (PVOID)text.data(), (DWORD)text.size());
        if (r != NO_ERROR)
        {
            log("send failed: %s", win_error(r).c_str());
            return false;
        }
        return true;
    }

    int WebSocket::receive_text(std::string& out)
    {
        out.clear();
        std::vector<char> buf(64 * 1024);
        for (;;)
        {
            HINTERNET ws = ws_;
            if (!ws) return -1;
            DWORD read = 0;
            WINHTTP_WEB_SOCKET_BUFFER_TYPE type{};
            DWORD r = WinHttpWebSocketReceive(ws, buf.data(), (DWORD)buf.size(), &read, &type);
            if (r != NO_ERROR)
            {
                if (ws_ && r != ERROR_WINHTTP_OPERATION_CANCELLED && r != ERROR_INVALID_OPERATION)
                    log("receive failed: %s", win_error(r).c_str());
                return -1;
            }
            if (type == WINHTTP_WEB_SOCKET_CLOSE_BUFFER_TYPE) return 0;
            out.append(buf.data(), read);
            if (type == WINHTTP_WEB_SOCKET_UTF8_MESSAGE_BUFFER_TYPE || type == WINHTTP_WEB_SOCKET_BINARY_MESSAGE_BUFFER_TYPE) return 1;
            // fragment: keep reading
        }
    }

    void WebSocket::close()
    {
        HINTERNET ws = ws_;
        ws_ = nullptr;
        if (ws)
        {
            WinHttpWebSocketClose(ws, WINHTTP_WEB_SOCKET_SUCCESS_CLOSE_STATUS, nullptr, 0);
            WinHttpCloseHandle(ws);
        }
        release();
    }

    void WebSocket::release()
    {
        if (request_) { WinHttpCloseHandle(request_); request_ = nullptr; }
        if (connect_) { WinHttpCloseHandle(connect_); connect_ = nullptr; }
        if (session_) { WinHttpCloseHandle(session_); session_ = nullptr; }
    }
}
