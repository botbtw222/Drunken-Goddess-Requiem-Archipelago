// Minimal WebSocket client over WinHTTP (system TLS, no OpenSSL). One receive and one send
// may be in flight at a time; close() from another thread aborts a blocked receive.
#pragma once
#include <mutex>
#include <string>
#include <windows.h>
#include <winhttp.h>

namespace dgr
{
    class WebSocket
    {
      public:
        ~WebSocket() { close(); }

        // url: [ws://|wss://]host[:port]  Returns false and fills err on failure.
        bool connect(const std::wstring& host, unsigned short port, bool secure, std::string& err);
        bool send_text(const std::string& text);
        // 1 = a text message was received, 0 = the peer closed, -1 = error / aborted
        int receive_text(std::string& out);
        void close();
        bool is_open() const { return ws_ != nullptr; }

      private:
        void release();
        HINTERNET session_{}, connect_{}, request_{}, ws_{};
        std::mutex send_mutex_;
    };

    // Splits "archipelago.gg:38281", "wss://host:port", "host" (default port 38281).
    struct Endpoint
    {
        std::wstring host;
        unsigned short port = 38281;
        int scheme = 0;  // 0 = unspecified (try wss then ws), 1 = wss, 2 = ws
    };
    Endpoint parse_endpoint(const std::string& address);
}
