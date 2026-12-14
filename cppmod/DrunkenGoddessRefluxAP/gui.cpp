#include "gui.hpp"
#include "ap_client.hpp"
#include "log.hpp"

#include <chrono>
#include <imgui.h>
#include <misc/cpp/imgui_stdlib.h>
#include <windows.h>

namespace dgr
{
    namespace
    {
        ApClient* g_client = nullptr;
        ConnectSettings g_fields;
        bool g_fields_loaded = false;
        std::string g_chat;
        bool g_minimized_after_connect = false;

        BOOL CALLBACK find_ue4ss_window(HWND hwnd, LPARAM lparam)
        {
            DWORD pid = 0;
            GetWindowThreadProcessId(hwnd, &pid);
            if (pid != GetCurrentProcessId()) return TRUE;
            wchar_t title[128]{};
            GetWindowTextW(hwnd, title, 127);
            if (wcsncmp(title, L"UE4SS Debugging Tools", 21) == 0)
            {
                *reinterpret_cast<HWND*>(lparam) = hwnd;
                return FALSE;
            }
            return TRUE;
        }
    }

    void gui_init(ApClient* client) { g_client = client; }

    // Returns true once the window is minimized.
    bool gui_minimize_window()
    {
        HWND hwnd = nullptr;
        EnumWindows(find_ue4ss_window, reinterpret_cast<LPARAM>(&hwnd));
        if (!hwnd)
        {
            log("minimize: UE4SS window not found");
            return false;
        }
        ShowWindow(hwnd, SW_MINIMIZE);
        bool ok = IsIconic(hwnd) != FALSE;
        if (!ok) log("minimize: window did not minimize");
        return ok;
    }

    void gui_render(RC::CppUserModBase*)
    {
        if (!g_client) return;
        if (!g_fields_loaded)
        {
            g_fields = g_client->settings();
            g_fields_loaded = true;
        }
        State st = g_client->state();
        bool busy = st == State::Connecting || st == State::Connected;

        ImGui::TextUnformatted("Drunken Goddess Reflux  x  Archipelago");
        ImGui::Separator();
        ImGui::Spacing();

        ImGui::BeginDisabled(busy);
        ImGui::SetNextItemWidth(360);
        ImGui::InputTextWithHint("Server", "archipelago.gg:38281", &g_fields.address);
        ImGui::SetNextItemWidth(360);
        ImGui::InputTextWithHint("Slot name", "the name from your YAML", &g_fields.slot);
        ImGui::SetNextItemWidth(360);
        ImGui::InputTextWithHint("Password", "leave empty if the room has none", &g_fields.password, ImGuiInputTextFlags_Password);
        ImGui::Checkbox("Remember the password", &g_fields.remember_password);
        ImGui::Checkbox("Connect automatically when the game starts", &g_fields.auto_connect);
        ImGui::EndDisabled();

        ImGui::Spacing();
        if (!busy)
        {
            bool can = !g_fields.slot.empty() && !g_fields.address.empty();
            ImGui::BeginDisabled(!can);
            if (ImGui::Button("Connect", ImVec2(160, 32)))
            {
                g_minimized_after_connect = false;
                g_client->connect(g_fields);
            }
            ImGui::EndDisabled();
            ImGui::SameLine();
            if (ImGui::Button("No Archipelago (play normally)", ImVec2(260, 32)))
            {
                g_client->play_vanilla();
                gui_minimize_window();
            }
        }
        else
        {
            if (ImGui::Button("Disconnect", ImVec2(160, 32))) g_client->disconnect();
            ImGui::SameLine();
            if (ImGui::Button("Hide this window", ImVec2(260, 32))) gui_minimize_window();
        }

        ImGui::Spacing();
        ImVec4 col = ImVec4(0.8f, 0.8f, 0.8f, 1.0f);
        if (st == State::Connected) col = ImVec4(0.4f, 0.9f, 0.4f, 1.0f);
        else if (st == State::Refused || st == State::Disconnected) col = ImVec4(0.95f, 0.5f, 0.4f, 1.0f);
        else if (st == State::Connecting) col = ImVec4(0.95f, 0.85f, 0.4f, 1.0f);
        ImGui::PushStyleColor(ImGuiCol_Text, col);
        ImGui::TextWrapped("%s", g_client->status_text().c_str());
        ImGui::PopStyleColor();

        if (st == State::Connected)
        {
            bool alive = g_client->mod_alive();
            ImGui::Text("Items received: %d    Checks sent: %d    Game mod: %s", g_client->items_received_count(), g_client->checks_sent_count(),
                        alive ? "running" : "waiting (it reports in once the game has loaded)");
            // After an automatic connect, get out of the way. Not in the first frames: the window is
            // still being shown by UE4SS then and a minimize that early gets undone.
            static auto connected_since = std::chrono::steady_clock::now();
            static auto last_try = std::chrono::steady_clock::now();
            static bool was_connected = false;
            auto now = std::chrono::steady_clock::now();
            if (!was_connected) { was_connected = true; connected_since = last_try = now; }
            if (!g_minimized_after_connect && g_fields.auto_connect && now - connected_since > std::chrono::seconds(2) && now - last_try > std::chrono::seconds(1))
            {
                last_try = now;
                // Give up after a while so a window the player restored on purpose stays up.
                if (gui_minimize_window() || now - connected_since > std::chrono::seconds(12)) g_minimized_after_connect = true;
            }
        }

        ImGui::Spacing();
        ImGui::Separator();
        ImGui::BeginDisabled(st != State::Connected);
        ImGui::SetNextItemWidth(-90);
        bool send = ImGui::InputTextWithHint("##chat", "chat or a server command such as !hint", &g_chat, ImGuiInputTextFlags_EnterReturnsTrue);
        ImGui::SameLine();
        if (ImGui::Button("Send", ImVec2(80, 0))) send = true;
        ImGui::EndDisabled();
        if (send && !g_chat.empty())
        {
            g_client->send_chat(g_chat);
            g_chat.clear();
        }
        ImGui::TextUnformatted("Log");
        ImGui::BeginChild("log", ImVec2(0, 0), ImGuiChildFlags_Borders);
        for (const auto& line : Log::get().snapshot()) ImGui::TextWrapped("%s", line.c_str());
        if (ImGui::GetScrollY() >= ImGui::GetScrollMaxY() - 20) ImGui::SetScrollHereY(1.0f);
        ImGui::EndChild();
    }
}
