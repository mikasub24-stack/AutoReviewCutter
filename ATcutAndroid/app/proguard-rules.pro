# ML Kit reaches its own classes by name.
-keep class com.google.mlkit.** { *; }
-keep class com.google.android.gms.internal.mlkit_** { *; }

# Nothing is written to the log in the build people install (libraries included).
-assumenosideeffects class android.util.Log {
    public static int v(...);
    public static int d(...);
    public static int i(...);
    public static int w(...);
    public static int e(...);
}

# The on-device voices: native code reaches these classes by name.
-keep class ai.onnxruntime.** { *; }
-keep class app.atcut.editor.SeaG2p { *; }
