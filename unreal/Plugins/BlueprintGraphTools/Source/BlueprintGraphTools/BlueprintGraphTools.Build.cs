

using UnrealBuildTool;

public class BlueprintGraphTools : ModuleRules
{
	public BlueprintGraphTools(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = ModuleRules.PCHUsageMode.UseExplicitOrSharedPCHs;

		PublicDependencyModuleNames.AddRange(new string[]
		{
			"Core",
			"CoreUObject",
			"Engine",
		});

		PrivateDependencyModuleNames.AddRange(new string[]
		{
			"UnrealEd",        // acces la nivel de editor
			"BlueprintGraph",  // tipurile de noduri K2, AST-ul Blueprint
			"GraphEditor",     // reprezentarea vizuală a grafului
			"KismetCompiler",  // pipeline-ul de compilare Blueprint
			"Slate",
			"SlateCore",
		});
	}
}

