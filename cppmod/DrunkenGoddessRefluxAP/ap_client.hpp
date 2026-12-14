// Archipelago client living inside the game. Replaces the Python bridge client: it holds the
// WebSocket connection and talks to the Lua mod through the same files in
// %LOCALAPPDATA%\DrunkenGoddessRefluxAP\ (session.txt, items.txt, checks.log, deathlink.txt).
#pragma once
#include <atomic>
#include <chrono>
#include <cstdint>
#include <map>
#include <memory>
#include <mutex>
#include <set>
#include <string>
#include <thread>
#include <vector>

#include "websocket.hpp"

namespace dgr
{
    struct ConnectSettings
    {
        std::string address = "archipelago.gg:38281";
        std::string slot;
        std::string password;
        bool remember_password = false;
        bool auto_connect = false;
    };

    enum class State { Idle, Connecting, Connected, Refused, Disconnected, Vanilla };

    class ApClient
    {
      public:
        ApClient();
        ~ApClient();

        void start();  // loads saved settings, starts the network thread (auto-connects if asked)
        void stop();

        // GUI actions
        void connect(const ConnectSettings& s);
        void disconnect();          // user-driven: no reconnect
        void play_vanilla();        // "No Archipelago": disconnect and remove session.txt
        void send_chat(const std::string& text);

        // Called from UE4SS's update loop: polls checks.log.
        void tick();

        State state() const { return state_.load(); }
        std::string status_text();
        ConnectSettings settings();
        std::wstring bridge_dir() const { return bridge_dir_; }
        int items_received_count();
        int checks_sent_count();
        bool mod_alive();

      private:
        // network thread
        void run();
        bool try_connect(std::string& err);
        void on_message(const std::string& text);
        void send_json(const std::string& text);
        void send_connect();

        // bridge files
        std::wstring path(const wchar_t* name) const;
        void atomic_write(const std::wstring& file, const std::string& text);
        void write_session();
        void write_items();
        void load_state();
        void save_state();
        void load_settings();
        void save_settings();
        void poll_checks();
        void handle_event(const std::string& key);
        std::vector<std::string> locations_for_event(const std::string& key);
        void check_locations(const std::vector<int64_t>& ids, const std::vector<std::string>& names);
        void maybe_goal();
        void set_status(State s, const std::string& text);

        std::wstring bridge_dir_;
        std::thread thread_;
        std::atomic<bool> running_{false};
        std::atomic<bool> want_connect_{false};
        std::atomic<bool> user_disconnect_{false};
        std::atomic<State> state_{State::Idle};
        std::shared_ptr<WebSocket> ws_;
        std::mutex m_;              // guards everything below
        ConnectSettings settings_;
        std::string status_;
        std::string uuid_;
        std::string seed_name_;
        std::string session_;
        int slot_ = 0;
        int team_ = 0;
        std::map<int, std::string> player_names_;
        std::map<int, std::string> player_games_;
        std::set<int64_t> missing_;
        std::set<int64_t> checked_;
        struct Item { int64_t id; int player; };
        std::vector<Item> items_;
        std::string slot_data_;     // raw JSON of slot_data
        bool death_link_ = false;
        int required_endings_ = 1;
        std::vector<std::string> starting_keys_;
        bool finished_ = false;
        int battle_wins_ = 0;
        std::set<std::string> sent_keys_;
        std::set<std::string> unknown_events_;
        long long checks_offset_ = 0;
        int checks_sent_ = 0;
        double last_death_sent_ = 0;
        std::chrono::steady_clock::time_point last_poll_{};
    };
}
