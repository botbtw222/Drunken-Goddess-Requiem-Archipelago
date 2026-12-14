#include "ap_client.hpp"
#include "log.hpp"
#include "world_data.hpp"

#include <algorithm>
#include <cctype>
#include <ctime>
#include <fstream>
#include <sstream>
#include <windows.h>
#include <shlobj.h>

#include <nlohmann/json.hpp>
using json = nlohmann::json;

namespace dgr
{
    namespace
    {
        std::string lower(std::string s)
        {
            for (auto& c : s) c = (char)std::tolower((unsigned char)c);
            return s;
        }
        bool starts_with(const std::string& s, const char* p) { return s.rfind(p, 0) == 0; }
        long long digits(const std::string& s)
        {
            size_t i = 0;
            while (i < s.size() && !std::isdigit((unsigned char)s[i])) ++i;
            if (i == s.size()) return -1;
            return std::atoll(s.c_str() + i);
        }
        std::string to_utf8(const std::wstring& w)
        {
            if (w.empty()) return {};
            int n = WideCharToMultiByte(CP_UTF8, 0, w.data(), (int)w.size(), nullptr, 0, nullptr, nullptr);
            std::string s(n, 0);
            WideCharToMultiByte(CP_UTF8, 0, w.data(), (int)w.size(), s.data(), n, nullptr, nullptr);
            return s;
        }
        std::wstring to_wide(const std::string& s)
        {
            if (s.empty()) return {};
            int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), nullptr, 0);
            std::wstring w(n, 0);
            MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), w.data(), n);
            return w;
        }
        double now_seconds()
        {
            using namespace std::chrono;
            return duration<double>(system_clock::now().time_since_epoch()).count();
        }

        // lookup tables built once from world_data.hpp
        struct Tables
        {
            std::map<std::string, const world::LocationDef*> loc_by_key;
            std::map<std::string, const world::LocationDef*> loc_by_name;
            std::map<int64_t, const world::LocationDef*> loc_by_id;
            std::map<int64_t, const world::ItemDef*> item_by_id;
            std::vector<std::pair<std::string, const world::LocationDef*>> souls;      // lower-case suffix
            std::vector<std::pair<std::string, const world::LocationDef*>> key_items;  // lower-case suffix
            std::vector<long long> coin_thresholds;
            int battle_win_max = 0;
            Tables()
            {
                for (const auto& l : world::LOCATIONS)
                {
                    loc_by_key[l.key] = &l;
                    loc_by_name[l.name] = &l;
                    loc_by_id[l.id] = &l;
                    std::string k = l.key;
                    if (starts_with(k, "soul:")) souls.emplace_back(lower(k.substr(5)), &l);
                    if (starts_with(k, "key_item:")) key_items.emplace_back(lower(k.substr(9)), &l);
                    if (starts_with(k, "coins:")) coin_thresholds.push_back(digits(k));
                    if (starts_with(k, "battle_wins:")) battle_win_max = std::max(battle_win_max, (int)digits(k));
                }
                std::sort(coin_thresholds.begin(), coin_thresholds.end());
                for (const auto& it : world::ITEMS) item_by_id[it.id] = &it;
            }
        };
        const Tables& tables()
        {
            static Tables t;
            return t;
        }
    }

    ApClient::ApClient()
    {
        wchar_t* p = nullptr;
        if (SUCCEEDED(SHGetKnownFolderPath(FOLDERID_LocalAppData, 0, nullptr, &p)) && p)
        {
            bridge_dir_ = std::wstring(p) + L"\\DrunkenGoddessRefluxAP";
            CoTaskMemFree(p);
        }
        else
        {
            bridge_dir_ = L".\\DrunkenGoddessRefluxAP";
        }
        CreateDirectoryW(bridge_dir_.c_str(), nullptr);
        Log::get().set_path(path(L"client.log"));
        char buf[40];
        std::snprintf(buf, sizeof buf, "%08x%08x%08x", (unsigned)GetTickCount(), (unsigned)GetCurrentProcessId(), (unsigned)std::time(nullptr));
        uuid_ = buf;
    }

    ApClient::~ApClient() { stop(); }

    std::wstring ApClient::path(const wchar_t* name) const { return bridge_dir_ + L"\\" + name; }

    void ApClient::start()
    {
        load_settings();
        running_ = true;
        thread_ = std::thread([this] { run(); });
        ConnectSettings s = settings();
        if (s.auto_connect && !s.slot.empty())
        {
            log("auto-connecting to %s as %s", s.address.c_str(), s.slot.c_str());
            set_status(State::Connecting, "Connecting to " + s.address + "...");
            want_connect_ = true;
        }
        else
        {
            set_status(State::Idle, "Not connected. Enter the room address and your slot name, then press Connect.");
        }
    }

    void ApClient::stop()
    {
        if (!running_) return;
        running_ = false;
        want_connect_ = false;
        if (auto ws = ws_) ws->close();
        if (thread_.joinable()) thread_.join();
    }

    void ApClient::connect(const ConnectSettings& s)
    {
        {
            std::lock_guard<std::mutex> g(m_);
            settings_ = s;
        }
        save_settings();
        user_disconnect_ = false;
        if (auto ws = ws_) ws->close();  // drop any current connection; run() reconnects
        want_connect_ = true;
        set_status(State::Connecting, "Connecting to " + s.address + "...");
    }

    void ApClient::disconnect()
    {
        user_disconnect_ = true;
        want_connect_ = false;
        if (auto ws = ws_) ws->close();
        set_status(State::Disconnected, "Disconnected.");
    }

    void ApClient::play_vanilla()
    {
        disconnect();
        DeleteFileW(path(L"session.txt").c_str());
        {
            std::lock_guard<std::mutex> g(m_);
            settings_.auto_connect = false;
        }
        save_settings();
        set_status(State::Vanilla, "Archipelago is off. The game runs as normal (restart the game to change this).");
        log("playing without Archipelago; session.txt removed");
    }

    void ApClient::send_chat(const std::string& text)
    {
        if (state() != State::Connected || text.empty()) return;
        json j = { { "cmd", "Say" }, { "text", text } };
        send_json(json::array({ j }).dump());
    }

    void ApClient::set_status(State s, const std::string& text)
    {
        state_ = s;
        std::lock_guard<std::mutex> g(m_);
        status_ = text;
    }

    std::string ApClient::status_text()
    {
        std::lock_guard<std::mutex> g(m_);
        return status_;
    }

    ConnectSettings ApClient::settings()
    {
        std::lock_guard<std::mutex> g(m_);
        return settings_;
    }

    int ApClient::items_received_count()
    {
        std::lock_guard<std::mutex> g(m_);
        return (int)items_.size();
    }

    int ApClient::checks_sent_count()
    {
        std::lock_guard<std::mutex> g(m_);
        return checks_sent_;
    }

    bool ApClient::mod_alive()
    {
        WIN32_FILE_ATTRIBUTE_DATA fa{};
        if (!GetFileAttributesExW(path(L"status.txt").c_str(), GetFileExInfoStandard, &fa)) return false;
        FILETIME now;
        GetSystemTimeAsFileTime(&now);
        ULARGE_INTEGER a, b;
        a.LowPart = fa.ftLastWriteTime.dwLowDateTime; a.HighPart = fa.ftLastWriteTime.dwHighDateTime;
        b.LowPart = now.dwLowDateTime; b.HighPart = now.dwHighDateTime;
        return b.QuadPart - a.QuadPart < 20ull * 10000000ull;  // written in the last 20 s
    }

    // ------------------------------------------------------------------ settings (connect.ini)
    void ApClient::load_settings()
    {
        std::ifstream f(path(L"connect.ini"));
        if (!f) return;
        ConnectSettings s;
        std::string line;
        while (std::getline(f, line))
        {
            while (!line.empty() && (line.back() == '\r' || line.back() == '\n')) line.pop_back();
            auto eq = line.find('=');
            if (eq == std::string::npos) continue;
            std::string k = line.substr(0, eq), v = line.substr(eq + 1);
            if (k == "address") s.address = v;
            else if (k == "slot") s.slot = v;
            else if (k == "password") s.password = v;
            else if (k == "remember_password") s.remember_password = v == "1";
            else if (k == "auto_connect") s.auto_connect = v == "1";
        }
        std::lock_guard<std::mutex> g(m_);
        settings_ = s;
    }

    void ApClient::save_settings()
    {
        ConnectSettings s = settings();
        std::string out = "address=" + s.address + "\nslot=" + s.slot + "\npassword=" + (s.remember_password ? s.password : std::string()) +
                          "\nremember_password=" + (s.remember_password ? "1" : "0") + "\nauto_connect=" + (s.auto_connect ? "1" : "0") + "\n";
        atomic_write(L"connect.ini", out);
    }

    // ------------------------------------------------------------------ network thread
    void ApClient::run()
    {
        while (running_)
        {
            if (!want_connect_)
            {
                std::this_thread::sleep_for(std::chrono::milliseconds(100));
                continue;
            }
            std::string err;
            if (!try_connect(err))
            {
                set_status(State::Disconnected, "Could not connect: " + err + "  Retrying in 10 s.");
                log("connect failed: %s", err.c_str());
                for (int i = 0; i < 100 && running_ && want_connect_; ++i) std::this_thread::sleep_for(std::chrono::milliseconds(100));
                continue;
            }
            auto ws = ws_;
            std::string msg;
            for (;;)
            {
                int r = ws->receive_text(msg);
                if (r <= 0) break;
                try
                {
                    on_message(msg);
                }
                catch (const std::exception& e)
                {
                    log("bad message: %s", e.what());
                }
            }
            ws->close();
            ws_.reset();
            if (!running_) break;
            if (state() == State::Refused)
            {
                want_connect_ = false;  // a wrong slot or password does not fix itself
            }
            else if (want_connect_ && !user_disconnect_)
            {
                set_status(State::Disconnected, "Connection lost. Reconnecting in 5 s...");
                log("connection lost; reconnecting");
                for (int i = 0; i < 50 && running_ && want_connect_; ++i) std::this_thread::sleep_for(std::chrono::milliseconds(100));
            }
        }
    }

    bool ApClient::try_connect(std::string& err)
    {
        ConnectSettings s = settings();
        Endpoint ep = parse_endpoint(s.address);
        if (ep.host.empty()) { err = "no server address"; return false; }
        if (s.slot.empty()) { err = "no slot name"; return false; }
        auto ws = std::make_shared<WebSocket>();
        std::string e1, e2;
        bool ok = false;
        // No scheme given: public servers (archipelago.gg) speak TLS, local ones usually do not.
        bool local = ep.host == L"localhost" || ep.host == L"127.0.0.1" || ep.host == L"::1";
        bool try_secure = ep.scheme != 2, try_plain = ep.scheme != 1;
        bool secure_first = ep.scheme == 1 || (ep.scheme == 0 && !local);
        for (int attempt = 0; attempt < 2 && !ok; ++attempt)
        {
            bool secure = (attempt == 0) == secure_first;
            if (secure && !try_secure) continue;
            if (!secure && !try_plain) continue;
            std::string& e = secure ? e1 : e2;
            ok = ws->connect(ep.host, ep.port, secure, e);
            if (!ok && attempt == 0 && ep.scheme == 0) log("%s failed (%s); trying %s", secure ? "wss" : "ws", e.c_str(), secure ? "plain ws" : "wss");
        }
        if (!ok)
        {
            err = ep.scheme == 1 || (ep.scheme == 0 && local && !e1.empty() && e2.empty()) ? e1 : (e2.empty() ? e1 : e2);
            return false;
        }
        ws_ = ws;
        set_status(State::Connecting, "Connected to " + s.address + ", waiting for the room...");
        log("socket open to %s:%u", to_utf8(ep.host).c_str(), ep.port);
        return true;
    }

    void ApClient::send_json(const std::string& text)
    {
        if (auto ws = ws_) ws->send_text(text);
    }

    void ApClient::send_connect()
    {
        ConnectSettings s = settings();
        json j = {
            { "cmd", "Connect" },
            { "game", world::GAME_NAME },
            { "name", s.slot },
            { "password", s.password },
            { "uuid", uuid_ },
            { "version", { { "major", 0 }, { "minor", 6 }, { "build", 3 }, { "class", "Version" } } },
            { "items_handling", 7 },
            { "tags", json::array({ "AP" }) },
            { "slot_data", true },
        };
        send_json(json::array({ j }).dump());
    }

    void ApClient::on_message(const std::string& text)
    {
        json arr = json::parse(text);
        if (!arr.is_array()) return;
        for (const auto& msg : arr)
        {
            std::string cmd = msg.value("cmd", "");
            if (cmd == "RoomInfo")
            {
                {
                    std::lock_guard<std::mutex> g(m_);
                    seed_name_ = msg.value("seed_name", "");
                }
                send_connect();
            }
            else if (cmd == "ConnectionRefused")
            {
                std::string why;
                for (const auto& e : msg.value("errors", json::array())) why += (why.empty() ? "" : ", ") + e.get<std::string>();
                if (why == "InvalidSlot") why = "no slot with that name in this room";
                else if (why == "InvalidPassword") why = "wrong password";
                else if (why == "InvalidGame") why = "that slot is not a Drunken Goddess Reflux slot";
                else if (why == "IncompatibleVersion") why = "the server wants a newer client";
                set_status(State::Refused, "Refused: " + why);
                log("connection refused: %s", why.c_str());
            }
            else if (cmd == "Connected")
            {
                bool death_link;
                {
                    std::lock_guard<std::mutex> g(m_);
                    slot_ = msg.value("slot", 0);
                    team_ = msg.value("team", 0);
                    player_names_.clear();
                    player_names_[0] = "Archipelago";  // the server itself (starting inventory, !getitem)
                    for (const auto& p : msg.value("players", json::array()))
                        if (p.value("team", 0) == team_) player_names_[p.value("slot", 0)] = p.value("alias", p.value("name", "?"));
                    player_games_.clear();
                    if (msg.contains("slot_info"))
                        for (auto it = msg["slot_info"].begin(); it != msg["slot_info"].end(); ++it)
                            player_games_[std::atoi(it.key().c_str())] = it.value().value("game", "");
                    missing_.clear();
                    checked_.clear();
                    for (const auto& v : msg.value("missing_locations", json::array())) missing_.insert(v.get<int64_t>());
                    for (const auto& v : msg.value("checked_locations", json::array())) checked_.insert(v.get<int64_t>());
                    json sd = msg.value("slot_data", json::object());
                    slot_data_ = sd.dump();
                    death_link_ = sd.value("death_link", 0) != 0;
                    death_link = death_link_;
                    required_endings_ = std::max(1, sd.value("required_endings", 1));
                    starting_keys_.clear();
                    for (const auto& v : sd.value("starting_trick_keys", json::array())) starting_keys_.push_back(v.get<std::string>());
                    for (const auto& v : sd.value("starting_drink_keys", json::array())) starting_keys_.push_back(v.get<std::string>());
                    std::string seed = sd.value("seed_name", seed_name_);
                    if (seed.empty()) seed = "seed";
                    session_ = seed + "_" + std::to_string(slot_);
                    items_.clear();
                    finished_ = false;
                    std::string wv = sd.value("world_version", "");
                    if (!wv.empty() && wv != world::WORLD_VERSION)
                        log("note: the multiworld was generated with apworld %s, this mod has %s", wv.c_str(), world::WORLD_VERSION);
                }
                load_state();
                write_session();
                write_items();
                if (death_link)
                {
                    json j = { { "cmd", "ConnectUpdate" }, { "tags", json::array({ "AP", "DeathLink" }) } };
                    send_json(json::array({ j }).dump());
                }
                ConnectSettings s = settings();
                set_status(State::Connected, "Connected as " + s.slot + ". Start playing; items and checks sync automatically.");
                std::lock_guard<std::mutex> g(m_);
                log("connected: session %s, %zu locations left", session_.c_str(), missing_.size());
            }
            else if (cmd == "ReceivedItems")
            {
                int index = msg.value("index", 0);
                bool resync = false;
                {
                    std::lock_guard<std::mutex> g(m_);
                    if (index == 0) items_.clear();
                    if (index != (int)items_.size())
                    {
                        resync = true;
                    }
                    else
                    {
                        for (const auto& it : msg.value("items", json::array()))
                            items_.push_back({ it.value("item", (int64_t)0), it.value("player", 0) });
                    }
                }
                if (resync)
                {
                    log("item index mismatch; asking the server to resend");
                    send_json(json::array({ json{ { "cmd", "Sync" } } }).dump());
                }
                else
                {
                    write_items();
                }
            }
            else if (cmd == "RoomUpdate")
            {
                if (msg.contains("checked_locations"))
                {
                    std::lock_guard<std::mutex> g(m_);
                    for (const auto& v : msg["checked_locations"])
                    {
                        checked_.insert(v.get<int64_t>());
                        missing_.erase(v.get<int64_t>());
                    }
                }
            }
            else if (cmd == "Bounce")
            {
                bool dl = false;
                for (const auto& t : msg.value("tags", json::array())) if (t == "DeathLink") dl = true;
                if (dl && msg.contains("data"))
                {
                    std::string source = msg["data"].value("source", "someone");
                    ConnectSettings s = settings();
                    if (source != s.slot)
                    {
                        std::ofstream f(path(L"deathlink.txt"), std::ios::app);
                        f << now_seconds() << "|" << source << "\n";
                        log("death link from %s", source.c_str());
                    }
                }
            }
            else if (cmd == "PrintJSON")
            {
                std::string out;
                std::lock_guard<std::mutex> g(m_);
                for (const auto& part : msg.value("data", json::array()))
                {
                    std::string type = part.value("type", "text");
                    std::string txt = part.value("text", "");
                    if (type == "player_id")
                    {
                        auto it = player_names_.find(std::atoi(txt.c_str()));
                        out += it != player_names_.end() ? it->second : "Player " + txt;
                    }
                    else if (type == "item_id")
                    {
                        int player = part.value("player", 0);
                        auto g_it = player_games_.find(player);
                        auto it = tables().item_by_id.find(std::atoll(txt.c_str()));
                        if (g_it != player_games_.end() && g_it->second == world::GAME_NAME && it != tables().item_by_id.end()) out += it->second->name;
                        else out += "an item";
                    }
                    else if (type == "location_id")
                    {
                        int player = part.value("player", 0);
                        auto g_it = player_games_.find(player);
                        auto it = tables().loc_by_id.find(std::atoll(txt.c_str()));
                        if (g_it != player_games_.end() && g_it->second == world::GAME_NAME && it != tables().loc_by_id.end()) out += it->second->name;
                        else out += "a location";
                    }
                    else
                    {
                        out += txt;
                    }
                }
                if (!out.empty()) Log::get().write("| " + out);
            }
            else if (cmd == "InvalidPacket")
            {
                log("server rejected a packet: %s", msg.dump().c_str());
            }
        }
    }

    // ------------------------------------------------------------------ bridge files
    void ApClient::atomic_write(const std::wstring& file, const std::string& text)
    {
        std::wstring full = path(file.c_str());
        std::wstring tmp = full + L".tmp";
        {
            std::ofstream f(tmp, std::ios::binary | std::ios::trunc);
            f << text;
        }
        if (!MoveFileExW(tmp.c_str(), full.c_str(), MOVEFILE_REPLACE_EXISTING))
            log("could not replace %s (error %lu)", to_utf8(file).c_str(), GetLastError());
    }

    void ApClient::write_session()
    {
        std::string out;
        {
            std::lock_guard<std::mutex> g(m_);
            json sd = json::parse(slot_data_.empty() ? "{}" : slot_data_);
            std::string starting;
            for (const auto& k : starting_keys_) starting += (starting.empty() ? "" : ",") + k;
            out = "session=" + session_ + "\nslot_name=" + settings_.slot + "\nworld_version=" + world::WORLD_VERSION +
                  "\ngate_tricks=1\ngate_drinks=1\nshuffle_key_items=" + std::string(sd.value("shuffle_key_items", 1) ? "1" : "0") +
                  "\ndeath_link=" + (death_link_ ? "1" : "0") + "\nstarting=" + starting + "\n";
        }
        atomic_write(L"session.txt", out);
    }

    void ApClient::write_items()
    {
        std::string out;
        {
            std::lock_guard<std::mutex> g(m_);
            if (session_.empty()) return;
            out = session_ + "\n";
            int index = 0;
            for (const auto& it : items_)
            {
                ++index;
                auto def = tables().item_by_id.find(it.id);
                if (def == tables().item_by_id.end()) continue;
                auto pn = player_names_.find(it.player);
                out += std::to_string(index) + "|" + def->second->key + "|" + def->second->name + "|" + (pn != player_names_.end() ? pn->second : "?") + "\n";
            }
        }
        atomic_write(L"items.txt", out);
    }

    void ApClient::load_state()
    {
        std::lock_guard<std::mutex> g(m_);
        battle_wins_ = 0;
        sent_keys_.clear();
        checks_offset_ = 0;
        std::ifstream f(path((L"bridge_state_" + to_wide(session_) + L".json").c_str()));
        if (!f) return;
        try
        {
            json st = json::parse(f);
            battle_wins_ = st.value("battle_wins", 0);
            for (const auto& k : st.value("sent_keys", json::array())) sent_keys_.insert(k.get<std::string>());
        }
        catch (...) {}
    }

    void ApClient::save_state()
    {
        std::string text;
        std::wstring file;
        {
            std::lock_guard<std::mutex> g(m_);
            json st = { { "battle_wins", battle_wins_ }, { "sent_keys", json(sent_keys_) } };
            text = st.dump();
            file = L"bridge_state_" + to_wide(session_) + L".json";
        }
        atomic_write(file, text);
    }

    // ------------------------------------------------------------------ events from the Lua mod
    void ApClient::tick()
    {
        auto now = std::chrono::steady_clock::now();
        if (now - last_poll_ < std::chrono::milliseconds(300)) return;
        last_poll_ = now;
        if (state() != State::Connected) return;
        try
        {
            poll_checks();
        }
        catch (const std::exception& e)
        {
            log("poll error: %s", e.what());
        }
    }

    void ApClient::poll_checks()
    {
        std::wstring file = path(L"checks.log");
        WIN32_FILE_ATTRIBUTE_DATA fa{};
        if (!GetFileAttributesExW(file.c_str(), GetFileExInfoStandard, &fa)) return;
        long long size = ((long long)fa.nFileSizeHigh << 32) | fa.nFileSizeLow;
        if (size < checks_offset_) checks_offset_ = 0;
        if (size == checks_offset_) return;
        std::ifstream f(file, std::ios::binary);
        f.seekg(checks_offset_);
        std::string chunk((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
        auto last_nl = chunk.find_last_of('\n');  // only consume complete lines
        if (last_nl == std::string::npos) return;
        chunk.resize(last_nl + 1);
        checks_offset_ += (long long)chunk.size();
        std::string session;
        {
            std::lock_guard<std::mutex> g(m_);
            session = session_;
        }
        std::istringstream ss(chunk);
        std::string line;
        while (std::getline(ss, line))
        {
            while (!line.empty() && (line.back() == '\r' || line.back() == ' ')) line.pop_back();
            auto bar = line.find('|');
            if (bar == std::string::npos) continue;
            if (line.substr(0, bar) != session) continue;
            handle_event(line.substr(bar + 1));
        }
    }

    std::vector<std::string> ApClient::locations_for_event(const std::string& key)
    {
        const Tables& t = tables();
        std::vector<std::string> names;
        auto exact = t.loc_by_key.find(key);
        if (exact != t.loc_by_key.end()) return { exact->second->name };
        auto colon = key.find(':');
        std::string kind = key.substr(0, colon), raw = colon == std::string::npos ? "" : key.substr(colon + 1);
        std::string raw_l = lower(raw);
        if (kind == "ending" || kind == "trick_used" || kind == "drink_unlocked" || kind == "battle_win_level")
        {
            long long n = digits(raw);
            if (n >= 0)
            {
                auto it = t.loc_by_key.find(kind + ":" + std::to_string(n));
                if (it != t.loc_by_key.end()) names.push_back(it->second->name);
            }
        }
        else if (kind == "soul")
        {
            for (const auto& [suffix, loc] : t.souls)
                if (raw_l.find(suffix) != std::string::npos || suffix.find(raw_l) != std::string::npos) names.push_back(loc->name);
        }
        else if (kind == "key_item")
        {
            for (const auto& [suffix, loc] : t.key_items)
                if (raw_l.find(suffix) != std::string::npos) names.push_back(loc->name);
        }
        else if (kind == "coins")
        {
            long long n = std::max(0LL, digits(raw));
            for (long long th : t.coin_thresholds)
                if (n >= th) names.push_back(t.loc_by_key.at("coins:" + std::to_string(th))->name);
        }
        else if (kind == "rabbit")
        {
            auto it = t.loc_by_key.find("rabbit:1");
            if (it != t.loc_by_key.end()) names.push_back(it->second->name);
        }
        return names;
    }

    void ApClient::handle_event(const std::string& key)
    {
        const Tables& t = tables();
        std::vector<std::string> names;
        if (key == "death")
        {
            if (death_link_ && now_seconds() - last_death_sent_ > 5)
            {
                last_death_sent_ = now_seconds();
                ConnectSettings s = settings();
                json j = { { "cmd", "Bounce" }, { "tags", json::array({ "DeathLink" }) },
                           { "data", { { "time", now_seconds() }, { "source", s.slot }, { "cause", s.slot + " vomited out their soul in Pandemonium." } } } };
                send_json(json::array({ j }).dump());
                log("death link sent");
            }
            return;
        }
        if (starts_with(key, "battle_win"))
        {
            {
                std::lock_guard<std::mutex> g(m_);
                if (!sent_keys_.count(key))
                {
                    battle_wins_++;
                    for (int n = 1; n <= std::min(battle_wins_, t.battle_win_max); ++n)
                    {
                        auto it = t.loc_by_key.find("battle_wins:" + std::to_string(n));
                        if (it != t.loc_by_key.end()) names.push_back(it->second->name);
                    }
                    sent_keys_.insert(key);
                }
            }
            std::string lvl = key.substr(0, key.find('@'));
            if (starts_with(lvl, "battle_win:")) lvl = "battle_win_level:" + lvl.substr(11);
            for (const auto& n : locations_for_event(lvl)) names.push_back(n);
        }
        else if (starts_with(key, "battle_lose") || starts_with(key, "achievement:") || starts_with(key, "info:"))
        {
            return;
        }
        else
        {
            names = locations_for_event(key);
            std::lock_guard<std::mutex> g(m_);
            sent_keys_.insert(key);
        }
        if (names.empty())
        {
            std::lock_guard<std::mutex> g(m_);
            if (!unknown_events_.count(key))
            {
                unknown_events_.insert(key);
                log("event from the game with no location mapped: %s", key.c_str());
            }
            return;
        }
        std::vector<int64_t> ids;
        std::vector<std::string> new_names;
        for (const auto& n : names)
        {
            auto it = t.loc_by_name.find(n);
            if (it == t.loc_by_name.end()) continue;
            ids.push_back(it->second->id);
            new_names.push_back(n);
        }
        check_locations(ids, new_names);
        save_state();
        maybe_goal();
    }

    void ApClient::check_locations(const std::vector<int64_t>& ids, const std::vector<std::string>& names)
    {
        std::vector<int64_t> fresh;
        std::string shown;
        {
            std::lock_guard<std::mutex> g(m_);
            for (size_t i = 0; i < ids.size(); ++i)
            {
                if (missing_.count(ids[i]))
                {
                    fresh.push_back(ids[i]);
                    missing_.erase(ids[i]);
                    checked_.insert(ids[i]);
                    shown += (shown.empty() ? "" : ", ") + names[i];
                }
            }
            checks_sent_ += (int)fresh.size();
        }
        if (fresh.empty()) return;
        json j = { { "cmd", "LocationChecks" }, { "locations", fresh } };
        send_json(json::array({ j }).dump());
        log("check: %s", shown.c_str());
    }

    void ApClient::maybe_goal()
    {
        int endings = 0;
        {
            std::lock_guard<std::mutex> g(m_);
            if (finished_) return;
            for (const auto& k : sent_keys_)
                if (starts_with(k, "ending:") && !locations_for_event(k).empty()) endings++;
            if (endings < required_endings_) return;
            finished_ = true;
        }
        json j = { { "cmd", "StatusUpdate" }, { "status", 30 } };
        send_json(json::array({ j }).dump());
        log("goal reached (%d ending(s)); victory sent", endings);
    }
}
