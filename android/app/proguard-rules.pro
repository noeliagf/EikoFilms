# kotlinx.serialization keeps its own generated serializers; keep the API models' companions.
-keepclassmembers class io.github.noeliagf.eikofilms.api.models.** { *** Companion; *** serializer(...); }
-keep,allowobfuscation interface io.github.noeliagf.eikofilms.api.apis.**
