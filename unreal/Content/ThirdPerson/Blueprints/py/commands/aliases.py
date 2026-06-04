"""commands/aliases.py — Friendly name registry for generic UE function calls."""

FUNCTION_ALIASES: dict[str, tuple[str, str, str]] = {
    # ── System ──
    "GetDisplayName": (
        "/Script/Engine.KismetSystemLibrary", "GetDisplayName",
        "Get the display name of an object"
    ),
    "PrintWarning": (
        "/Script/Engine.KismetSystemLibrary", "PrintWarning",
        "Print a warning string to the log"
    ),
    "IsValid": (
        "/Script/Engine.KismetSystemLibrary", "IsValid",
        "Check if an object reference is valid"
    ),
    "GetGameTimeInSeconds": (
        "/Script/Engine.KismetSystemLibrary", "GetGameTimeInSeconds",
        "Get the current game time"
    ),
    "SetTimer": (
        "/Script/Engine.KismetSystemLibrary", "K2_SetTimer",
        "Set a timer by function name"
    ),
    "ClearTimer": (
        "/Script/Engine.KismetSystemLibrary", "K2_ClearTimer",
        "Clear a timer by function name"
    ),

    # ── Math ──
    "Abs": ("/Script/Engine.KismetMathLibrary", "Abs", "Absolute value (int)"),
    "AbsFloat": ("/Script/Engine.KismetMathLibrary", "Abs_Double", "Absolute value (float)"),
    "Clamp": ("/Script/Engine.KismetMathLibrary", "Clamp", "Clamp int between min and max"),
    "ClampFloat": ("/Script/Engine.KismetMathLibrary", "FClamp", "Clamp float between min and max"),
    "Min": ("/Script/Engine.KismetMathLibrary", "Min", "Return the smaller of two ints"),
    "Max": ("/Script/Engine.KismetMathLibrary", "Max", "Return the larger of two ints"),
    "MinFloat": ("/Script/Engine.KismetMathLibrary", "FMin", "Return the smaller of two floats"),
    "MaxFloat": ("/Script/Engine.KismetMathLibrary", "FMax", "Return the larger of two floats"),
    "RandomInteger": ("/Script/Engine.KismetMathLibrary", "RandomInteger", "Random int from 0 to Max-1"),
    "RandomIntegerInRange": ("/Script/Engine.KismetMathLibrary", "RandomIntegerInRange", "Random int between Min and Max (inclusive)"),
    "RandomFloat": ("/Script/Engine.KismetMathLibrary", "RandomFloat", "Random float 0.0 to 1.0"),
    "RandomFloatInRange": ("/Script/Engine.KismetMathLibrary", "RandomFloatInRange", "Random float between Min and Max"),
    "Sqrt": ("/Script/Engine.KismetMathLibrary", "Sqrt", "Square root"),
    "Sin": ("/Script/Engine.KismetMathLibrary", "Sin", "Sine (radians)"),
    "Cos": ("/Script/Engine.KismetMathLibrary", "Cos", "Cosine (radians)"),
    "DegToRad": ("/Script/Engine.KismetMathLibrary", "DegreesToRadians", "Convert degrees to radians"),
    "RadToDeg": ("/Script/Engine.KismetMathLibrary", "RadiansToDegrees", "Convert radians to degrees"),
    "Lerp": ("/Script/Engine.KismetMathLibrary", "Lerp", "Linear interpolation between A and B"),

    # ── String ──
    "Concat": ("/Script/Engine.KismetStringLibrary", "Concat_StrStr", "Concatenate two strings"),
    "StringLength": ("/Script/Engine.KismetStringLibrary", "Len", "Get string length"),
    "Contains": ("/Script/Engine.KismetStringLibrary", "Contains", "Check if string contains substring"),
    "ToUpper": ("/Script/Engine.KismetStringLibrary", "ToUpper", "Convert string to uppercase"),
    "ToLower": ("/Script/Engine.KismetStringLibrary", "ToLower", "Convert string to lowercase"),
    "IntToString": ("/Script/Engine.KismetStringLibrary", "Conv_IntToString", "Convert int to string"),
    "FloatToString": ("/Script/Engine.KismetStringLibrary", "Conv_DoubleToString", "Convert float to string"),
    "BoolToString": ("/Script/Engine.KismetStringLibrary", "Conv_BoolToString", "Convert bool to string"),

    # ── Gameplay ──
    "GetActorLocation": ("/Script/Engine.Actor", "K2_GetActorLocation", "Get actor's world location"),
    "SetActorLocation": ("/Script/Engine.Actor", "K2_SetActorLocation", "Set actor's world location"),
    "GetActorRotation": ("/Script/Engine.Actor", "K2_GetActorRotation", "Get actor's world rotation"),
    "SetActorRotation": ("/Script/Engine.Actor", "K2_SetActorRotation", "Set actor's world rotation"),
    "GetActorForwardVector": ("/Script/Engine.Actor", "GetActorForwardVector", "Get actor's forward direction vector"),
    "DestroyActor": ("/Script/Engine.Actor", "K2_DestroyActor", "Destroy this actor"),
    "GetActorScale3D": ("/Script/Engine.Actor", "GetActorScale3D", "Get actor's world scale"),

    # ── World / Spawning ──
    "SpawnActor": ("/Script/Engine.GameplayStatics", "BeginDeferredActorSpawnFromClass", "Begin spawning an actor from class"),
    "GetPlayerCharacter": ("/Script/Engine.GameplayStatics", "GetPlayerCharacter", "Get the player character (index 0)"),
    "GetPlayerController": ("/Script/Engine.GameplayStatics", "GetPlayerController", "Get the player controller (index 0)"),
    "GetGameMode": ("/Script/Engine.GameplayStatics", "GetGameMode", "Get the current game mode"),
    "GetWorldDeltaSeconds": ("/Script/Engine.GameplayStatics", "GetWorldDeltaSeconds", "Get delta time for this frame"),
    "GetTimeSeconds": ("/Script/Engine.GameplayStatics", "GetTimeSeconds", "Get time since world was brought up"),

    # ── AI ──
    "GetAIController": ("/Script/AIModule.AIBlueprintHelperLibrary", "GetAIController", "Get the AI controller of a pawn"),
    "GetBlackboardValue": ("/Script/AIModule.AIBlueprintHelperLibrary", "GetBlackboardValueAsObject", "Get a value from the AI blackboard"),

    # ── Physics ──
    "AddForce": ("/Script/Engine.PrimitiveComponent", "AddForce", "Add a force to a primitive component"),
    "AddImpulse": ("/Script/Engine.PrimitiveComponent", "AddImpulse", "Add an impulse to a primitive component"),

    # ── Debug ──
    "DrawDebugLine": ("/Script/Engine.KismetSystemLibrary", "DrawDebugLine", "Draw a debug line in the world"),
    "DrawDebugSphere": ("/Script/Engine.KismetSystemLibrary", "DrawDebugSphere", "Draw a debug sphere in the world"),
    "DrawDebugString": ("/Script/Engine.KismetSystemLibrary", "DrawDebugString", "Draw debug text in the world"),
}


def resolve_alias(name: str) -> tuple[str, str] | None:
    entry = FUNCTION_ALIASES.get(name)
    if entry is not None:
        return (entry[0], entry[1])
    name_lower = name.lower()
    for key, val in FUNCTION_ALIASES.items():
        if key.lower() == name_lower:
            return (val[0], val[1])
    return None


def list_aliases() -> list[str]:
    lines = []
    for alias, (cls, fn, desc) in FUNCTION_ALIASES.items():
        lines.append(f"{alias} -> {cls}::{fn} -- {desc}")
    return lines
