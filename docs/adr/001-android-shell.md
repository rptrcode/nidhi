# 001 Android shell and local development connection

**Context**\
Android is the first client for the modular FastAPI backend. Phase 0 needs a
repeatable build and an emulator or device against a disposable local server.

**Decision**\
Use one Kotlin and Jetpack Compose application module and check in the Gradle
wrapper. Use Android CLI to build and deploy through that project. Keep HTTP
transport in the Android core package and connection state in a ViewModel.
Configure the local server origin through a debug Gradle property. Enable
cleartext only in the debug manifest. The release variant requires separate
server configuration.

**Trade-offs**\
Native Compose supports future device workflows and requires maintaining a JDK,
Android SDK, and compatible Gradle and Android plugin versions. A local
cleartext endpoint makes emulator testing straightforward and limits this
build configuration to synthetic development data.
