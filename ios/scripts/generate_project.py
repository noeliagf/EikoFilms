"""Writes ios/EikoFilms.xcodeproj/project.pbxproj (folders are synchronized: no file lists)."""
import hashlib, pathlib, sys

def oid(name):  # stable 24-hex object ids
    return hashlib.md5(name.encode()).hexdigest()[:24].upper()

I = {n: oid(n) for n in """PROJECT MAINGROUP PRODUCTS APP_PRODUCT TEST_PRODUCT UITEST_PRODUCT APP_GROUP TEST_GROUP UITEST_GROUP
APP_TARGET TEST_TARGET UITEST_TARGET APP_SOURCES APP_FRAMEWORKS APP_RESOURCES TEST_SOURCES TEST_FRAMEWORKS TEST_RESOURCES
UITEST_SOURCES UITEST_FRAMEWORKS UITEST_RESOURCES TEST_PROXY UITEST_PROXY TEST_DEP UITEST_DEP PROJ_DEBUG PROJ_RELEASE
APP_DEBUG APP_RELEASE TEST_DEBUG TEST_RELEASE UITEST_DEBUG UITEST_RELEASE PROJ_LIST APP_LIST TEST_LIST UITEST_LIST""".split()}

def settings(d):
    return "\n".join(f"\t\t\t\t{k} = {v};" for k, v in d.items())

common = {
    "ALWAYS_SEARCH_USER_PATHS": "NO", "CLANG_ENABLE_MODULES": "YES", "CLANG_ENABLE_OBJC_ARC": "YES",
    "COPY_PHASE_STRIP": "NO", "ENABLE_STRICT_OBJC_MSGSEND": "YES", "ENABLE_USER_SCRIPT_SANDBOXING": "YES",
    "GCC_C_LANGUAGE_STANDARD": "gnu17", "IPHONEOS_DEPLOYMENT_TARGET": "18.0", "SDKROOT": "iphoneos",
    "SWIFT_VERSION": "6.0", "LOCALIZATION_PREFERS_STRING_CATALOGS": "YES",
}
debug = {**common, "DEBUG_INFORMATION_FORMAT": "dwarf", "ENABLE_TESTABILITY": "YES", "GCC_OPTIMIZATION_LEVEL": "0",
         "ONLY_ACTIVE_ARCH": "YES", "SWIFT_OPTIMIZATION_LEVEL": '"-Onone"',
         "SWIFT_ACTIVE_COMPILATION_CONDITIONS": '"DEBUG $(inherited)"'}
release = {**common, "DEBUG_INFORMATION_FORMAT": '"dwarf-with-dsym"', "SWIFT_COMPILATION_MODE": "wholemodule",
           "VALIDATE_PRODUCT": "YES", "ENABLE_NS_ASSERTIONS": "NO"}
app = {
    "ASSETCATALOG_COMPILER_APPICON_NAME": "AppIcon", "ASSETCATALOG_COMPILER_GLOBAL_ACCENT_COLOR_NAME": "AccentColor",
    "CODE_SIGN_STYLE": "Automatic", "CURRENT_PROJECT_VERSION": "1", "MARKETING_VERSION": "1.0",
    "GENERATE_INFOPLIST_FILE": "YES", "INFOPLIST_FILE": '"EikoFilms-Info.plist"',
    "INFOPLIST_KEY_CFBundleDisplayName": "EikoFilms",
    "INFOPLIST_KEY_UIApplicationSceneManifest_Generation": "YES",
    "INFOPLIST_KEY_UIApplicationSupportsIndirectInputEvents": "YES",
    "INFOPLIST_KEY_UILaunchScreen_Generation": "YES",
    "INFOPLIST_KEY_UISupportedInterfaceOrientations_iPhone": '"UIInterfaceOrientationPortrait UIInterfaceOrientationLandscapeLeft UIInterfaceOrientationLandscapeRight"',
    "INFOPLIST_KEY_UISupportedInterfaceOrientations_iPad": '"UIInterfaceOrientationPortrait UIInterfaceOrientationPortraitUpsideDown UIInterfaceOrientationLandscapeLeft UIInterfaceOrientationLandscapeRight"',
    "LD_RUNPATH_SEARCH_PATHS": '"$(inherited) @executable_path/Frameworks"',
    "PRODUCT_BUNDLE_IDENTIFIER": "io.github.noeliagf.eikofilms", "PRODUCT_NAME": '"$(TARGET_NAME)"',
    "SWIFT_EMIT_LOC_STRINGS": "YES", "TARGETED_DEVICE_FAMILY": '"1,2"',
    # The simulator shares the Mac's network, so localhost reaches the API directly.
    "API_BASE_URL": '"http://localhost:8000"',
}
test = {"BUNDLE_LOADER": '"$(TEST_HOST)"', "CODE_SIGN_STYLE": "Automatic", "GENERATE_INFOPLIST_FILE": "YES",
        "PRODUCT_BUNDLE_IDENTIFIER": "io.github.noeliagf.eikofilms.tests", "PRODUCT_NAME": '"$(TARGET_NAME)"',
        "TARGETED_DEVICE_FAMILY": '"1,2"',
        "TEST_HOST": '"$(BUILT_PRODUCTS_DIR)/EikoFilms.app/$(BUNDLE_EXECUTABLE_FOLDER_PATH)/EikoFilms"'}
uitest = {"CODE_SIGN_STYLE": "Automatic", "GENERATE_INFOPLIST_FILE": "YES",
          "PRODUCT_BUNDLE_IDENTIFIER": "io.github.noeliagf.eikofilms.uitests", "PRODUCT_NAME": '"$(TARGET_NAME)"',
          "TARGETED_DEVICE_FAMILY": '"1,2"', "TEST_TARGET_NAME": "EikoFilms"}

def config(key, name, d):
    return f"""\t\t{I[key]} /* {name} */ = {{
\t\t\tisa = XCBuildConfiguration;
\t\t\tbuildSettings = {{
{settings(d)}
\t\t\t}};
\t\t\tname = {name};
\t\t}};"""

def phases(prefix):
    out = []
    for kind, isa in (("SOURCES", "PBXSourcesBuildPhase"), ("FRAMEWORKS", "PBXFrameworksBuildPhase"),
                      ("RESOURCES", "PBXResourcesBuildPhase")):
        out.append(f"\t\t{I[prefix + '_' + kind]} = {{isa = {isa}; buildActionMask = 2147483647; files = (); runOnlyForDeploymentPostprocessing = 0; }};")
    return out

def target(prefix, name, product, ptype, deps):
    return f"""\t\t{I[prefix + '_TARGET']} /* {name} */ = {{
\t\t\tisa = PBXNativeTarget;
\t\t\tbuildConfigurationList = {I[prefix + '_LIST']};
\t\t\tbuildPhases = ({I[prefix + '_SOURCES']}, {I[prefix + '_FRAMEWORKS']}, {I[prefix + '_RESOURCES']}, );
\t\t\tbuildRules = ( );
\t\t\tdependencies = ({deps});
\t\t\tfileSystemSynchronizedGroups = ({I[prefix + '_GROUP']}, );
\t\t\tname = {name};
\t\t\tpackageProductDependencies = ( );
\t\t\tproductName = {name};
\t\t\tproductReference = {I[prefix + '_PRODUCT']};
\t\t\tproductType = "{ptype}";
\t\t}};"""

def clist(key, name, dkey, rkey):
    return f"""\t\t{I[key]} /* {name} */ = {{
\t\t\tisa = XCConfigurationList;
\t\t\tbuildConfigurations = ({I[dkey]}, {I[rkey]}, );
\t\t\tdefaultConfigurationIsVisible = 0;
\t\t\tdefaultConfigurationName = Release;
\t\t}};"""

objs = [
    f"\t\t{I['TEST_PROXY']} = {{isa = PBXContainerItemProxy; containerPortal = {I['PROJECT']}; proxyType = 1; remoteGlobalIDString = {I['APP_TARGET']}; remoteInfo = EikoFilms; }};",
    f"\t\t{I['UITEST_PROXY']} = {{isa = PBXContainerItemProxy; containerPortal = {I['PROJECT']}; proxyType = 1; remoteGlobalIDString = {I['APP_TARGET']}; remoteInfo = EikoFilms; }};",
    f"\t\t{I['APP_PRODUCT']} /* EikoFilms.app */ = {{isa = PBXFileReference; explicitFileType = wrapper.application; includeInIndex = 0; path = EikoFilms.app; sourceTree = BUILT_PRODUCTS_DIR; }};",
    f"\t\t{I['TEST_PRODUCT']} /* EikoFilmsTests.xctest */ = {{isa = PBXFileReference; explicitFileType = wrapper.cfbundle; includeInIndex = 0; path = EikoFilmsTests.xctest; sourceTree = BUILT_PRODUCTS_DIR; }};",
    f"\t\t{I['UITEST_PRODUCT']} /* EikoFilmsUITests.xctest */ = {{isa = PBXFileReference; explicitFileType = wrapper.cfbundle; includeInIndex = 0; path = EikoFilmsUITests.xctest; sourceTree = BUILT_PRODUCTS_DIR; }};",
    f"\t\t{I['APP_GROUP']} /* EikoFilms */ = {{isa = PBXFileSystemSynchronizedRootGroup; path = EikoFilms; sourceTree = \"<group>\"; }};",
    f"\t\t{I['TEST_GROUP']} /* EikoFilmsTests */ = {{isa = PBXFileSystemSynchronizedRootGroup; path = EikoFilmsTests; sourceTree = \"<group>\"; }};",
    f"\t\t{I['UITEST_GROUP']} /* EikoFilmsUITests */ = {{isa = PBXFileSystemSynchronizedRootGroup; path = EikoFilmsUITests; sourceTree = \"<group>\"; }};",
    *phases("APP"), *phases("TEST"), *phases("UITEST"),
    f"\t\t{I['MAINGROUP']} = {{isa = PBXGroup; children = ({I['APP_GROUP']}, {I['TEST_GROUP']}, {I['UITEST_GROUP']}, {I['PRODUCTS']}, ); sourceTree = \"<group>\"; }};",
    f"\t\t{I['PRODUCTS']} /* Products */ = {{isa = PBXGroup; children = ({I['APP_PRODUCT']}, {I['TEST_PRODUCT']}, {I['UITEST_PRODUCT']}, ); name = Products; sourceTree = \"<group>\"; }};",
    target("APP", "EikoFilms", "EikoFilms.app", "com.apple.product-type.application", ""),
    target("TEST", "EikoFilmsTests", "", "com.apple.product-type.bundle.unit-test", f"{I['TEST_DEP']}, "),
    target("UITEST", "EikoFilmsUITests", "", "com.apple.product-type.bundle.ui-testing", f"{I['UITEST_DEP']}, "),
    f"""\t\t{I['PROJECT']} /* Project object */ = {{
\t\t\tisa = PBXProject;
\t\t\tattributes = {{
\t\t\t\tBuildIndependentTargetsInParallel = 1;
\t\t\t\tLastSwiftUpdateCheck = 2700;
\t\t\t\tLastUpgradeCheck = 2700;
\t\t\t\tTargetAttributes = {{
\t\t\t\t\t{I['APP_TARGET']} = {{ CreatedOnToolsVersion = 27.0; }};
\t\t\t\t\t{I['TEST_TARGET']} = {{ CreatedOnToolsVersion = 27.0; TestTargetID = {I['APP_TARGET']}; }};
\t\t\t\t\t{I['UITEST_TARGET']} = {{ CreatedOnToolsVersion = 27.0; TestTargetID = {I['APP_TARGET']}; }};
\t\t\t\t}};
\t\t\t}};
\t\t\tbuildConfigurationList = {I['PROJ_LIST']};
\t\t\tdevelopmentRegion = en;
\t\t\thasScannedForEncodings = 0;
\t\t\tknownRegions = (en, Base, );
\t\t\tmainGroup = {I['MAINGROUP']};
\t\t\tminimizedProjectReferenceProxies = 1;
\t\t\tpreferredProjectObjectVersion = 77;
\t\t\tproductRefGroup = {I['PRODUCTS']};
\t\t\tprojectDirPath = "";
\t\t\tprojectRoot = "";
\t\t\ttargets = ({I['APP_TARGET']}, {I['TEST_TARGET']}, {I['UITEST_TARGET']}, );
\t\t}};""",
    f"\t\t{I['TEST_DEP']} = {{isa = PBXTargetDependency; target = {I['APP_TARGET']}; targetProxy = {I['TEST_PROXY']}; }};",
    f"\t\t{I['UITEST_DEP']} = {{isa = PBXTargetDependency; target = {I['APP_TARGET']}; targetProxy = {I['UITEST_PROXY']}; }};",
    config("PROJ_DEBUG", "Debug", debug), config("PROJ_RELEASE", "Release", release),
    config("APP_DEBUG", "Debug", app), config("APP_RELEASE", "Release", app),
    config("TEST_DEBUG", "Debug", test), config("TEST_RELEASE", "Release", test),
    config("UITEST_DEBUG", "Debug", uitest), config("UITEST_RELEASE", "Release", uitest),
    clist("PROJ_LIST", 'Build configuration list for PBXProject "EikoFilms"', "PROJ_DEBUG", "PROJ_RELEASE"),
    clist("APP_LIST", 'Build configuration list for PBXNativeTarget "EikoFilms"', "APP_DEBUG", "APP_RELEASE"),
    clist("TEST_LIST", 'Build configuration list for PBXNativeTarget "EikoFilmsTests"', "TEST_DEBUG", "TEST_RELEASE"),
    clist("UITEST_LIST", 'Build configuration list for PBXNativeTarget "EikoFilmsUITests"', "UITEST_DEBUG", "UITEST_RELEASE"),
]
text = "// !$*UTF8*$!\n{\n\tarchiveVersion = 1;\n\tclasses = {\n\t};\n\tobjectVersion = 77;\n\tobjects = {\n\n" + "\n".join(objs) + f"\n\t}};\n\trootObject = {I['PROJECT']} /* Project object */;\n}}\n"
out = pathlib.Path(sys.argv[1]); out.write_text(text)
scheme = f"""<?xml version="1.0" encoding="UTF-8"?>
<Scheme LastUpgradeVersion = "2700" version = "1.7">
   <BuildAction parallelizeBuildables = "YES" buildImplicitDependencies = "YES">
      <BuildActionEntries>
         <BuildActionEntry buildForTesting = "YES" buildForRunning = "YES" buildForProfiling = "YES" buildForArchiving = "YES" buildForAnalyzing = "YES">
            <BuildableReference BuildableIdentifier = "primary" BlueprintIdentifier = "{I['APP_TARGET']}" BuildableName = "EikoFilms.app" BlueprintName = "EikoFilms" ReferencedContainer = "container:EikoFilms.xcodeproj"/>
         </BuildActionEntry>
      </BuildActionEntries>
   </BuildAction>
   <TestAction buildConfiguration = "Debug" selectedDebuggerIdentifier = "Xcode.DebuggerFoundation.Debugger.LLDB" selectedLauncherIdentifier = "Xcode.DebuggerFoundation.Launcher.LLDB" shouldUseLaunchSchemeArgsEnv = "YES">
      <Testables>
         <TestableReference skipped = "NO" parallelizable = "YES">
            <BuildableReference BuildableIdentifier = "primary" BlueprintIdentifier = "{I['TEST_TARGET']}" BuildableName = "EikoFilmsTests.xctest" BlueprintName = "EikoFilmsTests" ReferencedContainer = "container:EikoFilms.xcodeproj"/>
         </TestableReference>
         <TestableReference skipped = "NO">
            <BuildableReference BuildableIdentifier = "primary" BlueprintIdentifier = "{I['UITEST_TARGET']}" BuildableName = "EikoFilmsUITests.xctest" BlueprintName = "EikoFilmsUITests" ReferencedContainer = "container:EikoFilms.xcodeproj"/>
         </TestableReference>
      </Testables>
   </TestAction>
   <LaunchAction buildConfiguration = "Debug" selectedDebuggerIdentifier = "Xcode.DebuggerFoundation.Debugger.LLDB" selectedLauncherIdentifier = "Xcode.DebuggerFoundation.Launcher.LLDB" launchStyle = "0" useCustomWorkingDirectory = "NO" ignoresPersistentStateOnLaunch = "NO" debugDocumentVersioning = "YES" debugServiceExtension = "internal" allowLocationSimulation = "YES">
      <BuildableProductRunnable runnableDebuggingMode = "0">
         <BuildableReference BuildableIdentifier = "primary" BlueprintIdentifier = "{I['APP_TARGET']}" BuildableName = "EikoFilms.app" BlueprintName = "EikoFilms" ReferencedContainer = "container:EikoFilms.xcodeproj"/>
      </BuildableProductRunnable>
   </LaunchAction>
   <ProfileAction buildConfiguration = "Release" shouldUseLaunchSchemeArgsEnv = "YES" savedToolIdentifier = "" useCustomWorkingDirectory = "NO" debugDocumentVersioning = "YES"/>
   <AnalyzeAction buildConfiguration = "Debug"/>
   <ArchiveAction buildConfiguration = "Release" revealArchiveInOrganizer = "YES"/>
</Scheme>
"""
(out.parent / "xcshareddata/xcschemes/EikoFilms.xcscheme").write_text(scheme)
