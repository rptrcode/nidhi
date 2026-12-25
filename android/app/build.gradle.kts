import java.net.URI

plugins {
    id("com.android.application")
    kotlin("android")
    id("org.jetbrains.kotlin.plugin.compose")
}

val debugApiBaseUrl = providers.gradleProperty("nidhiApiBaseUrl")
    .orElse("http://10.0.2.2:9169")

android {
    namespace = "com.nidhiwealth"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.nidhiwealth"
        minSdk = 24
        targetSdk = 36
        versionCode = 1
        versionName = "0.1.0"
        buildConfigField("String", "API_BASE_URL", "\"\"")
    }

    buildTypes {
        create("remote") {
            initWith(getByName("release"))
            applicationIdSuffix = ".remote"
            signingConfig = signingConfigs.getByName("debug")
            val origin = providers.gradleProperty("nidhiRemoteApiBaseUrl").orNull
            if (origin != null) {
                val url = URI(origin)
                require(
                    url.scheme == "https" && url.host != null &&
                        url.userInfo == null && url.rawPath in listOf("", "/") &&
                        url.rawQuery == null && url.rawFragment == null
                ) { "nidhiRemoteApiBaseUrl must be an HTTPS origin" }
                buildConfigField("String", "API_BASE_URL", "\"${url.toASCIIString()}\"")
            }
        }
        debug {
            val url = URI(debugApiBaseUrl.get())
            require(
                url.scheme in listOf("http", "https") && url.host != null &&
                    url.userInfo == null && url.rawPath in listOf("", "/") &&
                    url.rawQuery == null && url.rawFragment == null
            ) { "nidhiApiBaseUrl must be an HTTP(S) origin" }
            require(url.scheme == "https" || url.host in listOf("127.0.0.1", "localhost", "10.0.2.2")) {
                "Cleartext debug URLs must use local USB forwarding or the emulator host"
            }
            buildConfigField("String", "API_BASE_URL", "\"${url.toASCIIString()}\"")
        }
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

kotlin {
    compilerOptions {
        jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17)
    }
}

dependencies {
    implementation("androidx.biometric:biometric:1.1.0")
    implementation("androidx.fragment:fragment-ktx:1.9.2")
    implementation(platform("androidx.compose:compose-bom:2025.06.01"))
    implementation("androidx.activity:activity-compose:1.10.1")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.9.1")
    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx:2.9.1")
    testImplementation("junit:junit:4.13.2")
}
