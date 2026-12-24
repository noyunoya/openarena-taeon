#!/bin/bash
# Builds our OpenArena for Android from pelya's source. Run inside Ubuntu (WSL):  bash tools/build_oa_android.sh
# Needs ~/oa-android/{commandergenius,sdk} and build-essential, openjdk-21, zip, unzip.
TOOLS="$(cd "$(dirname "$0")" && pwd)"
export ANDROID_HOME=$HOME/oa-android/sdk ANDROID_SDK_ROOT=$HOME/oa-android/sdk ANDROID_NDK_HOME=$HOME/oa-android/sdk/ndk/29.0.14206865
export APP_ALLOW_MISSING_DEPS=true
export PATH=$ANDROID_NDK_HOME:$ANDROID_HOME/build-tools/36.0.0:$ANDROID_HOME/platform-tools:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
cd ~/oa-android/commandergenius
A=project/jni/application/openarena
sed -i "s/^MultiABI=.*/MultiABI='armeabi-v7a arm64-v8a'/; s/^AppFullName=.*/AppFullName=ws.openarena.liandri/" $A/AndroidAppSettings.cfg
mkdir -p ~/.android
[ -f ~/.android/debug.keystore ] || keytool -genkeypair -keystore ~/.android/debug.keystore -storepass android -keypass android -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Android Debug,O=Android,C=US"
sed -i "s/make -j8 -C vm BUILD_MISSIONPACK=0/make -j8 -C vm BUILD_MISSIONPACK=0 CC=\"gcc -std=gnu17\"/" $A/BuildVM.sh
sed -i "s/^CompiledLibraries=.*/CompiledLibraries=\"sdl_mixer sdl_image freetype vorbis ogg openal\"/" $A/AndroidAppSettings.cfg
sed -i "s/USE_CURL=1/USE_CURL=0/" $A/AndroidBuild.sh
git submodule update --init --recursive --depth 1 project/jni/sdl2_image project/jni/sdl2_mixer project/jni/sdl2_ttf 2>&1 | tail -3
touch $A/vm/code/tools/lcc/lburg/gram.c
( cd $A && ./BuildVM.sh ) > ~/oa-android/vm.log 2>&1; echo "vm exit $?"
python3 -I "$TOOLS/oa_android_folder.py" || exit 1
./build.sh openarena > ~/oa-android/build.log 2>&1; echo "build exit $?"
grep -nE '(^|: )(fatal )?error|Error [0-9]|FAILURE|What went wrong|No rule|not found' ~/oa-android/build.log | head -15; tail -15 ~/oa-android/build.log | cut -c1-200
