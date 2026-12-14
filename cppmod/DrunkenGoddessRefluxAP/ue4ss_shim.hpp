// The two UE4SSProgram functions a C++ mod needs to share UE4SS's ImGui context. Declared here
// instead of including UE4SSProgram.hpp, which needs the private Unreal headers. The mangled
// names match the exports of UE4SS.dll (see lib/UE4SS.def).
#pragma once
#include <imgui.h>

namespace RC
{
    class UE4SSProgram
    {
      public:
        __declspec(dllimport) static auto get_current_imgui_context() -> ImGuiContext*;
        __declspec(dllimport) static auto get_current_imgui_allocator_functions(ImGuiMemAllocFunc* alloc_func, ImGuiMemFreeFunc* free_func, void** user_data) -> void;
    };
}
