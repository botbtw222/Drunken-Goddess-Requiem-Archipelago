#pragma once
namespace RC { class CppUserModBase; }
namespace dgr
{
    class ApClient;
    void gui_init(ApClient* client);
    void gui_render(RC::CppUserModBase* self);   // the "Archipelago" tab in UE4SS's GUI window
    bool gui_minimize_window();                   // minimizes the UE4SS GUI window (this process only)
}
