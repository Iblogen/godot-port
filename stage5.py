# Jalankan dari root source Godot
def patch(path, anchor, text, after=False):
    s = open(path).read()
    assert s.count(anchor) == 1, f"anchor tidak cocok: {path}"
    s = s.replace(anchor, anchor + text if after else text + anchor)
    open(path, "w").write(s)

CPP = r'''#if defined(ANDROID_ENABLED) && defined(TOOLS_ENABLED)
static godot_plugins_initialize_fn android_init_coreclr(bool &r_runtime_initialized) {
	const char *env = getenv("GODOT_DOTNET_DIR");
	ERR_FAIL_NULL_V(env, nullptr);
	String dir = String::utf8(env);

	void *lib = dlopen("libmonosgen-2.0.so", RTLD_NOW | RTLD_GLOBAL);
	ERR_FAIL_NULL_V(lib, nullptr);

	typedef int (*init_fn)(const char *, const char *, int, const char **, const char **, void **, unsigned int *);
	typedef int (*delegate_fn)(void *, unsigned int, const char *, const char *, const char *, void **);
	init_fn init = (init_fn)dlsym(lib, "coreclr_initialize");
	delegate_fn create = (delegate_fn)dlsym(lib, "coreclr_create_delegate");
	ERR_FAIL_COND_V(!init || !create, nullptr);

	PackedStringArray tpa;
	for (const String &file : DirAccess::get_files_at(dir)) {
		if (file.ends_with(".dll")) {
			tpa.push_back(dir.path_join(file));
		}
	}

	CharString tpa_utf8 = String(":").join(tpa).utf8();
	CharString dir_utf8 = dir.utf8();
	const char *keys[] = { "TRUSTED_PLATFORM_ASSEMBLIES", "APP_CONTEXT_BASE_DIRECTORY" };
	const char *values[] = { tpa_utf8.get_data(), dir_utf8.get_data() };

	void *handle = nullptr;
	unsigned int domain_id = 0;
	int rc = init("godot", "GodotEditor", 2, keys, values, &handle, &domain_id);
	ERR_FAIL_COND_V_MSG(rc != 0, nullptr, "coreclr_initialize gagal");

	godot_plugins_initialize_fn plugins_init = nullptr;
	rc = create(handle, domain_id, "GodotPlugins", "GodotPlugins.Main", "InitializeFromEngine", (void **)&plugins_init);
	ERR_FAIL_COND_V_MSG(rc != 0, nullptr, "coreclr_create_delegate gagal");

	r_runtime_initialized = true;
	return plugins_init;
}
#endif

'''

gd = "modules/mono/mono_gd/gd_mono.cpp"
patch(gd, "void GDMono::initialize() {", CPP)

# Lewati cek folder GodotSharp, dll ada di GODOT_DOTNET_DIR
s = open(gd).read()
old = "#if !defined(APPLE_EMBEDDED_ENABLED)\n\t// Check that the .NET assemblies"
assert s.count(old) == 1
s = s.replace(old, "#if !defined(APPLE_EMBEDDED_ENABLED) && !defined(ANDROID_ENABLED)\n\t// Check that the .NET assemblies")
open(gd, "w").write(s)

patch(gd, "\tif (load_hostfxr(hostfxr_dll_handle)) {", '''#if defined(ANDROID_ENABLED) && defined(TOOLS_ENABLED)
	godot_plugins_initialize = android_init_coreclr(runtime_initialized);
	ERR_FAIL_NULL(godot_plugins_initialize);
#else
''')
patch(gd, "\tint32_t interop_funcs_size = 0;\n\tconst void **interop_funcs = godotsharp::get_runtime_interop_funcs", "#endif\n\n")

patch("modules/mono/csharp_script.cpp", "void CSharpLanguage::_editor_init_callback() {",
      "\n#ifdef ANDROID_ENABLED\n\treturn; // GodotTools belum diport\n#endif", after=True)

KT = '''
		val dotnetDir = java.io.File(filesDir, "dotnet").apply { mkdirs() }
		assets.list("dotnet")?.forEach { name ->
			assets.open("dotnet/$name").use { input ->
				java.io.File(dotnetDir, name).outputStream().use { input.copyTo(it) }
			}
		}
		Os.setenv("GODOT_DOTNET_DIR", dotnetDir.absolutePath, true)
		Os.setenv("DOTNET_SYSTEM_GLOBALIZATION_INVARIANT", "1", true)
'''
patch("platform/android/java/editor/src/main/java/org/godotengine/editor/BaseGodotEditor.kt",
      "override fun onCreate(savedInstanceState: Bundle?) {\n\t\tinstallSplashScreen()",
      KT, after=True)

f = "modules/mono/csharp_script.cpp"
s = open(f).read()
for old, new in [
    ('return (Error)(int)get_godotsharp_editor()->call(', 'if (!godotsharp_editor) {\n\t\treturn ERR_UNAVAILABLE;\n\t}\n\treturn (Error)(int)get_godotsharp_editor()->call('),
    ('return get_godotsharp_editor()->call("OverridesExternalEditor");', 'return godotsharp_editor && (bool)get_godotsharp_editor()->call("OverridesExternalEditor");'),
    ('get_godotsharp_editor()->get_node(', 'if (godotsharp_editor) get_godotsharp_editor()->get_node('),
]:
    assert s.count(old) == 1, old
    s = s.replace(old, new)
open(f, "w").write(s)
