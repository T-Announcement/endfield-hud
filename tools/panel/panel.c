#define _WIN32_WINNT 0x0A00
// Single STA, one borderless window. Serve the unmodified dashboard at its
// loopback URL. No exposure of host objects or command channels to the page.
#define UNICODE
#define COBJMACROS
#include <windows.h>
#include <WebView2.h>
#include <wchar.h>

static HWND frame;
static ICoreWebView2Controller *ctl;
static ICoreWebView2 *view;
static HRESULT result;
static PCWSTR page;
static double scale;
static int (WINAPI *should_close)(void);
static ULONGLONG deadline;
static HINSTANCE instance;
#define PANEL_CLASS L"EndfieldHUD.NativePanel"
#define FINISH (WM_APP + 37)
BOOL WINAPI DllMain(HINSTANCE h, DWORD reason, LPVOID reserved) {
    if (reason==DLL_PROCESS_ATTACH) instance=h;
    return TRUE;
}

// COM callbacks are process-lifetime singletons. Any WebView objects retained
// outside Invoke have their own reference, released when the panel closes.
#define HANDLER(Name, Type, Param, Arg) \
    static HRESULT STDMETHODCALLTYPE Name##_query(Type *self, REFIID id, void **out) { \
        if (!out) return E_POINTER; \
        *out=NULL; \
        if (IsEqualIID(id,&IID_IUnknown) || IsEqualIID(id,&IID_##Type)) { \
            *out=self; self->lpVtbl->AddRef(self); return S_OK; \
        } return E_NOINTERFACE; \
    } \
    static ULONG STDMETHODCALLTYPE Name##_ref(Type *self) {return 2;} \
    static ULONG STDMETHODCALLTYPE Name##_unref(Type *self) {return 1;} \
    static HRESULT STDMETHODCALLTYPE Name##_call(Type *,Param,Arg); \
    static Type##Vtbl Name##_vtable={Name##_query,Name##_ref,Name##_unref,Name##_call}; \
    static Type Name={&Name##_vtable}; \
    static HRESULT STDMETHODCALLTYPE Name##_call(Type *self,Param first,Arg second)

static void finish(HRESULT hr) {
    if (frame) PostMessageW(frame,FINISH,(WPARAM)hr,0);
}
static void resize(void) {
    RECT r;
    if (ctl && GetClientRect(frame,&r)) {
        ICoreWebView2Controller_put_Bounds(ctl,r);
        ICoreWebView2Controller_NotifyParentWindowPositionChanged(ctl);
    }
}
static void update_scale(void) {
    ICoreWebView2Controller3 *c3=NULL;
    if (scale>0 && SUCCEEDED(ICoreWebView2Controller_QueryInterface(ctl,&IID_ICoreWebView2Controller3,(void**)&c3))) {
        ICoreWebView2Controller3_put_ShouldDetectMonitorScaleChanges(c3,FALSE);
        ICoreWebView2Controller3_put_RasterizationScale(c3,scale);
        ICoreWebView2Controller3_Release(c3);
    }
}
__declspec(dllexport) void WINAPI PlacePanel(int x,int y,int width,int height,double factor) {
    scale=factor;
    if (frame) SetWindowPos(frame,NULL,x,y,width,height,SWP_NOZORDER|SWP_NOACTIVATE);
    if (ctl) {
        update_scale();
        resize();
    }
}
HANDLER(on_close,ICoreWebView2WindowCloseRequestedEventHandler,ICoreWebView2*,IUnknown*) {
    finish(S_OK);
    return S_OK;
}
HANDLER(on_failed,ICoreWebView2ProcessFailedEventHandler,ICoreWebView2*,ICoreWebView2ProcessFailedEventArgs*) {
    COREWEBVIEW2_PROCESS_FAILED_KIND kind;
    if (SUCCEEDED(ICoreWebView2ProcessFailedEventArgs_get_ProcessFailedKind(second,&kind))) {
        if (kind==COREWEBVIEW2_PROCESS_FAILED_KIND_RENDER_PROCESS_EXITED)
            ICoreWebView2_Reload(first);
        else if (kind==COREWEBVIEW2_PROCESS_FAILED_KIND_BROWSER_PROCESS_EXITED)
            finish(E_ABORT);
    }
    return S_OK;
}
HANDLER(on_start,ICoreWebView2NavigationStartingEventHandler,ICoreWebView2*,ICoreWebView2NavigationStartingEventArgs*) {
    LPWSTR uri=NULL;
    if (FAILED(ICoreWebView2NavigationStartingEventArgs_get_Uri(second,&uri)) || !uri || wcscmp(page,uri))
        ICoreWebView2NavigationStartingEventArgs_put_Cancel(second,TRUE);
    CoTaskMemFree(uri);
    return S_OK;
}
HANDLER(on_loaded,ICoreWebView2NavigationCompletedEventHandler,ICoreWebView2*,ICoreWebView2NavigationCompletedEventArgs*) {
    BOOL ok=FALSE;
    ICoreWebView2NavigationCompletedEventArgs_get_IsSuccess(second,&ok);
    if (!ok) {finish(E_FAIL);return S_OK;}
    deadline=0;
    ShowWindow(frame,SW_SHOWNOACTIVATE);
    resize();
    return S_OK;
}
HANDLER(on_controller,ICoreWebView2CreateCoreWebView2ControllerCompletedHandler,HRESULT,ICoreWebView2Controller*) {
    if (FAILED(first) || !second) {finish(FAILED(first)?first:E_FAIL);return S_OK;}
    ctl=second;
    ICoreWebView2Controller_AddRef(ctl);
    if (FAILED(ICoreWebView2Controller_get_CoreWebView2(ctl,&view)) || !view) {finish(E_FAIL);return S_OK;}
    update_scale();
    ICoreWebView2Controller_put_ZoomFactor(ctl,1.0);
    resize();
    ICoreWebView2Controller_put_IsVisible(ctl,TRUE);
    ICoreWebView2Settings *opt=NULL;
    if (SUCCEEDED(ICoreWebView2_get_Settings(view,&opt))) {
        ICoreWebView2Settings_put_IsStatusBarEnabled(opt,FALSE);
        ICoreWebView2Settings_put_AreDefaultContextMenusEnabled(opt,FALSE);
        ICoreWebView2Settings_put_AreDevToolsEnabled(opt,FALSE);
        ICoreWebView2Settings_put_AreHostObjectsAllowed(opt,FALSE);
        ICoreWebView2Settings_put_IsWebMessageEnabled(opt,FALSE);
        ICoreWebView2Settings_put_IsZoomControlEnabled(opt,FALSE);
        ICoreWebView2Settings_Release(opt);
    }
    ICoreWebView2_19 *low=NULL;
    if (SUCCEEDED(ICoreWebView2_QueryInterface(view,&IID_ICoreWebView2_19,(void**)&low))) {
        ICoreWebView2_19_put_MemoryUsageTargetLevel(low,COREWEBVIEW2_MEMORY_USAGE_TARGET_LEVEL_LOW);
        ICoreWebView2_19_Release(low);
    }
    EventRegistrationToken token;
    ICoreWebView2_add_WindowCloseRequested(view,&on_close,&token);
    ICoreWebView2_add_ProcessFailed(view,&on_failed,&token);
    ICoreWebView2_add_NavigationStarting(view,&on_start,&token);
    ICoreWebView2_add_NavigationCompleted(view,&on_loaded,&token);
    HRESULT hr=ICoreWebView2_Navigate(view,page);
    if (FAILED(hr)) finish(hr);
    return S_OK;
}
HANDLER(on_env,ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler,HRESULT,ICoreWebView2Environment*) {
    if (FAILED(first)||!second) {finish(FAILED(first)?first:E_FAIL);return S_OK;}
    HRESULT hr=ICoreWebView2Environment_CreateCoreWebView2Controller(second,frame,&on_controller);
    if (FAILED(hr)) finish(hr);
    return S_OK;
}
static LRESULT CALLBACK window_proc(HWND h,UINT msg,WPARAM wp,LPARAM lp) {
    switch(msg) {
        case WM_TIMER:
            if (should_close && should_close()) finish(S_OK);
            else if (deadline && GetTickCount64()>deadline) finish(HRESULT_FROM_WIN32(ERROR_TIMEOUT));
            return 0;
        case WM_SIZE: case WM_MOVE: resize();return 0;
        case WM_SETFOCUS:
            if (ctl) ICoreWebView2Controller_MoveFocus(ctl,COREWEBVIEW2_MOVE_FOCUS_REASON_PROGRAMMATIC);
            return 0;
        case WM_CLOSE: finish(S_OK);return 0;
        case FINISH: result=(HRESULT)wp;PostQuitMessage(0);return 0;
    }
    return DefWindowProcW(h,msg,wp,lp);
}
typedef HRESULT (STDAPICALLTYPE *CreateEnv)(PCWSTR,PCWSTR,ICoreWebView2EnvironmentOptions*,ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler*);
__declspec(dllexport) HRESULT WINAPI RunPanel(PCWSTR url,PCWSTR folder,CreateEnv create,
                                               int x,int y,int width,int height,double factor,
                                               int (WINAPI *stop)(void)) {
    HRESULT hr=CoInitializeEx(NULL,COINIT_APARTMENTTHREADED);
    if (FAILED(hr)) return hr;
    page=url;scale=factor;should_close=stop;result=E_FAIL;
    WNDCLASSW cls={0}; cls.hInstance=instance;cls.lpfnWndProc=window_proc;
    cls.hCursor=LoadCursor(NULL,IDC_ARROW);cls.lpszClassName=PANEL_CLASS;
    cls.hIcon=LoadIconW(GetModuleHandleW(NULL),MAKEINTRESOURCEW(1));
    if (!RegisterClassW(&cls)) {CoUninitialize();return E_FAIL;}
    frame=CreateWindowExW((GetSystemMetrics(SM_CMONITORS)==1 ? WS_EX_APPWINDOW : WS_EX_TOOLWINDOW),PANEL_CLASS,L"ENDFIELD // SYSTEM MONITOR",
                          WS_POPUP|WS_CLIPCHILDREN,x,y,width,height,NULL,NULL,instance,NULL);
    if (frame) {
        deadline=GetTickCount64()+20000;
        SetTimer(frame,1,250,NULL);
        hr=create(NULL,folder,NULL,&on_env);
        if (SUCCEEDED(hr)) {
            MSG msg;
            while (GetMessageW(&msg,NULL,0,0)>0) {
                TranslateMessage(&msg);
                DispatchMessageW(&msg);
            }
        } else result=hr;
        KillTimer(frame,1);
        if (ctl) ICoreWebView2Controller_Close(ctl);
        if (view) {ICoreWebView2_Release(view);view=NULL;}
        if (ctl) {ICoreWebView2Controller_Release(ctl);ctl=NULL;}
        DestroyWindow(frame); frame=NULL;
    }
    UnregisterClassW(PANEL_CLASS,instance);
    CoUninitialize();
    return result;
}
