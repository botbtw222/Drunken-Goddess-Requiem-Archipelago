// UE4SS C++ mod entry point. The Lua mod in ../Scripts does all the game-side work; this DLL
// adds the Archipelago connection and the connect window.
#include <chrono>
#include <cstring>
#include <thread>

#include <Mod/CppUserModBase.hpp>
#include <imgui.h>
#include <imgui_internal.h>

#include "ap_client.hpp"
#include "gui.hpp"
#include "log.hpp"
#include "ue4ss_shim.hpp"

using namespace RC;

class DrunkenGoddessRefluxAPMod : public CppUserModBase
{
  public:
    DrunkenGoddessRefluxAPMod() : CppUserModBase()
    {
        ModName = STR("DrunkenGoddessRefluxAP");
        ModVersion = STR("0.2.0");
        ModDescription = STR("Archipelago multiworld client for Drunken Goddess Reflux");
        ModAuthors = STR("DGR-AP");
        dgr::log("client dll loaded (0.2.0)");
        dgr::gui_init(&client_);
        client_.start();
    }

    ~DrunkenGoddessRefluxAPMod() override
    {
        client_.stop();
        dgr::log("client dll unloaded");
    }

    auto on_ui_init() -> void override
    {
        // Same job as UE4SS_ENABLE_IMGUI(), without touching UE4SSProgram's layout: wait for the
        // context (the GUI thread creates it), give up after a few seconds if the GUI is disabled.
        ImGuiContext* ctx = nullptr;
        for (int i = 0; i < 500 && !ctx; ++i)
        {
            ctx = UE4SSProgram::get_current_imgui_context();
            if (!ctx) std::this_thread::sleep_for(std::chrono::milliseconds(10));
        }
        if (!ctx)
        {
            dgr::log("UE4SS GUI is not enabled (GuiConsoleEnabled = 0); no connect window. Edit connect.ini or enable the GUI.");
            return;
        }
        ImGui::SetCurrentContext(ctx);
        ImGuiMemAllocFunc alloc_func{};
        ImGuiMemFreeFunc free_func{};
        void* user_data{};
        UE4SSProgram::get_current_imgui_allocator_functions(&alloc_func, &free_func, &user_data);
        ImGui::SetAllocatorFunctions(alloc_func, free_func, user_data);
        register_tab(STR("Archipelago"), &dgr::gui_render);
        tab_select_deadline_ = std::chrono::steady_clock::now() + std::chrono::seconds(15);
        dgr::log("Archipelago tab registered");
    }

    auto on_update() -> void override
    {
        client_.tick();
        select_our_tab();
    }

  private:
    // UE4SS opens its window on the Console tab. Ask ImGui to switch to ours once, so the connect
    // box is what the player sees. Uses ImGui internals: find the tab bar that holds a tab named
    // "Archipelago" and queue it as the next selection (a single ImGuiID write).
    void select_our_tab()
    {
        if (tab_selected_ || tab_select_deadline_ == std::chrono::steady_clock::time_point{}) return;
        if (std::chrono::steady_clock::now() > tab_select_deadline_)
        {
            tab_selected_ = true;
            return;
        }
        ImGuiContext* g = ImGui::GetCurrentContext();
        if (!g) return;
        for (int n = 0; n < g->TabBars.GetMapSize(); n++)
        {
            ImGuiTabBar* bar = g->TabBars.TryGetMapData(n);
            if (!bar) continue;
            for (const ImGuiTabItem& tab : bar->Tabs)
            {
                if (tab.NameOffset < 0 || tab.NameOffset >= bar->TabsNames.size()) continue;
                const char* name = bar->TabsNames.Buf.Data + tab.NameOffset;
                if (std::strcmp(name, "Archipelago") == 0)
                {
                    bar->NextSelectedTabId = tab.ID;
                    tab_selected_ = true;
                    return;
                }
            }
        }
    }

    bool tab_selected_ = false;
    std::chrono::steady_clock::time_point tab_select_deadline_{};

  private:
    dgr::ApClient client_;
};

#define DGR_API __declspec(dllexport)
extern "C"
{
    DGR_API CppUserModBase* start_mod() { return new DrunkenGoddessRefluxAPMod(); }
    DGR_API void uninstall_mod(CppUserModBase* mod) { delete mod; }
}
