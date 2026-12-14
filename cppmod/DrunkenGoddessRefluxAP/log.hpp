// Thread-safe logger: appends to <bridge dir>\client.log and keeps the last lines for the GUI.
#pragma once
#include <chrono>
#include <cstdio>
#include <deque>
#include <mutex>
#include <string>
#include <vector>

namespace dgr
{
    class Log
    {
      public:
        static Log& get()
        {
            static Log instance;
            return instance;
        }

        void set_path(const std::wstring& path)
        {
            std::lock_guard<std::mutex> g(m_);
            path_ = path;
        }

        void write(const std::string& line)
        {
            using namespace std::chrono;
            auto now = system_clock::to_time_t(system_clock::now());
            char ts[32];
            std::tm tm{};
            localtime_s(&tm, &now);
            std::strftime(ts, sizeof ts, "%H:%M:%S", &tm);
            std::string full = std::string(ts) + "  " + line;
            std::lock_guard<std::mutex> g(m_);
            lines_.push_back(full);
            while (lines_.size() > 400) lines_.pop_front();
            if (!path_.empty())
            {
                FILE* f = nullptr;
                if (_wfopen_s(&f, path_.c_str(), L"ab") == 0 && f)
                {
                    std::fputs(full.c_str(), f);
                    std::fputc('\n', f);
                    std::fclose(f);
                }
            }
        }

        std::vector<std::string> snapshot()
        {
            std::lock_guard<std::mutex> g(m_);
            return std::vector<std::string>(lines_.begin(), lines_.end());
        }

      private:
        std::mutex m_;
        std::wstring path_;
        std::deque<std::string> lines_;
    };

    template <class... Args>
    inline void log(const char* fmt, Args... args)
    {
        char buf[2048];
        std::snprintf(buf, sizeof buf, fmt, args...);
        Log::get().write(buf);
    }
    inline void log(const std::string& s) { Log::get().write(s); }
}
