# Jalankan dari root source Godot
def patch(path, anchor, text, after=False):
    s = open(path).read()
    assert s.count(anchor) == 1, f"anchor tidak cocok: {path}"
    s = s.replace(anchor, anchor + text if after else text + anchor)
    open(path, "w").write(s)

CPP = r'''#if defined(ANDROID_ENABLED) && defined(TOOLS_ENABLED)
// Tes tahap 3: cuma init runtime Mono, hasilnya ditampilkan lewat dialog.
static String android_runtime_smoke_test() {
	const char *env = getenv("GODOT_DOTNET_DIR");
	if (!env) {
		return "GODOT_DOTNET_DIR kosong";
	}
	String dir = String::utf8(env);

	void *lib = dlopen("libmonosgen-2.0.so", RTLD_NOW | RTLD_GLOBAL);
	if (!lib) {
		return String("dlopen gagal: ") + dlerror();
	}

	typedef int (*init_fn)(const char *, const char *, int, const char **, const char **, void **, unsigned int *);
	init_fn init = (init_fn)dlsym(lib, "coreclr_initialize");
	if (!init) {
		return "coreclr_initialize tidak ada";
	}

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
	return "coreclr_initialize rc=" + itos(rc) + ", dll=" + itos(tpa.size());
}
#endif

'''

gd = "modules/mono/mono_gd/gd_mono.cpp"
patch(gd, "void GDMono::initialize() {", CPP)
patch(gd, "void GDMono::initialize() {", '''
#if defined(ANDROID_ENABLED) && defined(TOOLS_ENABLED)
	OS::get_singleton()->alert(android_runtime_smoke_test(), "Tes .NET");
	return;
#endif''', after=True)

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
