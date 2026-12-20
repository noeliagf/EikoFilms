plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
    alias(libs.plugins.ksp)
    alias(libs.plugins.hilt)
    alias(libs.plugins.openapi.generator)
}

// ---------------------------------------------------------------------------------------------
// API client generated from the backend's contract (openapi/openapi.json at the repo root).
// Never edit the generated code: change the backend, re-export the spec and rebuild.
// ---------------------------------------------------------------------------------------------
val openApiOutput = layout.buildDirectory.dir("generated/openapi")

openApiGenerate {
    generatorName.set("kotlin")
    inputSpec.set(rootProject.file("../openapi/openapi.json").absolutePath)
    outputDir.set(openApiOutput)
    packageName.set("io.github.noeliagf.eikofilms.api")
    library.set("jvm-retrofit2")
    configOptions.set(
        mapOf(
            "serializationLibrary" to "kotlinx_serialization",
            "useCoroutines" to "true",
            "dateLibrary" to "java8",
            "enumPropertyNaming" to "UPPERCASE",
            "omitGradleWrapper" to "true",
            "sourceFolder" to "src/main/kotlin",
        ),
    )
    // Free-form JSON (e.g. the arguments of an assistant tool call) becomes a JsonElement:
    // the default, Map<String, Any>, can't be serialized by kotlinx.serialization.
    typeMappings.set(mapOf("AnyType" to "JsonElement"))
    importMappings.set(mapOf("JsonElement" to "kotlinx.serialization.json.JsonElement"))
    // Start from an empty folder, so models removed from the API don't linger.
    cleanupOutput.set(true)
    // Only the code: no README, docs or test stubs.
    generateApiDocumentation.set(false)
    generateModelDocumentation.set(false)
    generateApiTests.set(false)
    generateModelTests.set(false)
}

android {
    namespace = "io.github.noeliagf.eikofilms"
    // 37.1: current Compose and Coil releases need the Android 17 QPR1 SDK to compile.
    compileSdk {
        version = release(37) { minorApiLevel = 1 }
    }

    defaultConfig {
        applicationId = "io.github.noeliagf.eikofilms"
        minSdk = 29
        targetSdk = 37
        versionCode = 1
        versionName = "0.1.0"

        // Local development: run `adb reverse tcp:8000 tcp:8000` so the device's localhost:8000
        // is forwarded to the Mac's. Works for emulators and USB phones alike, and unlike
        // 10.0.2.2 it isn't blocked by Android 17's local network protection.
        // Override with: ./gradlew assembleDebug -PapiBaseUrl=https://api.example.com/
        val apiBaseUrl = providers.gradleProperty("apiBaseUrl").getOrElse("http://localhost:8000/")
        buildConfigField("String", "API_BASE_URL", "\"$apiBaseUrl\"")
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    testOptions {
        // Robolectric needs the merged resources and manifest to inflate real Android views.
        unitTests.isIncludeAndroidResources = true
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    sourceSets {
        getByName("main") {
            kotlin.srcDir("build/generated/openapi/src/main/kotlin")
        }
    }
}

// Regenerate the client before compiling.
tasks.named("preBuild") { dependsOn(tasks.named("openApiGenerate")) }

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.navigation.compose)
    implementation(libs.androidx.datastore.preferences)

    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.ui.tooling.preview)
    implementation(libs.compose.material3)
    implementation(libs.compose.material.icons)
    debugImplementation(libs.compose.ui.tooling)

    implementation(libs.hilt.android)
    ksp(libs.hilt.compiler)
    implementation(libs.hilt.navigation.compose)

    implementation(libs.retrofit)
    implementation(libs.retrofit.kotlinx.serialization)
    implementation(libs.retrofit.scalars)
    implementation(libs.okhttp)
    implementation(libs.okhttp.logging)
    implementation(libs.kotlinx.serialization.json)
    implementation(libs.kotlinx.coroutines.android)

    implementation(libs.coil.compose)
    implementation(libs.coil.network.okhttp)
    implementation(libs.tink.android)

    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.test)

    // Compose UI tests that run on the JVM through Robolectric: no emulator needed, so they run in CI.
    testImplementation(platform(libs.compose.bom))
    testImplementation(libs.compose.ui.test.junit4)
    testImplementation(libs.robolectric)
    testImplementation(libs.androidx.test.junit)
    // Registers the empty activity createComposeRule() hosts screens in. Robolectric only reads the
    // app's merged manifest, so this must be debugImplementation; it never reaches a release build.
    debugImplementation(libs.compose.ui.test.manifest)
}
