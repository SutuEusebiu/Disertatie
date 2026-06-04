#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "EdGraph/EdGraphPin.h"
#include "BlueprintGraphToolsLibrary.generated.h"

class UEdGraph;
class UEdGraphNode;
class UBlueprint;

/**
 * Python-callable utilities for manipulating Blueprint function graphs.
 *
 * From Python:
 *   node = unreal.BlueprintGraphToolsLibrary.add_node_to_graph(graph, cls, x, y)
 *   unreal.BlueprintGraphToolsLibrary.set_call_function_reference(node, "/Script/Engine.KismetSystemLibrary", "PrintString")
 *   ok   = unreal.BlueprintGraphToolsLibrary.connect_pins_by_name(node_a, "then", node_b, "execute")
 *   pins = unreal.BlueprintGraphToolsLibrary.get_node_pin_names(node)
 */
UCLASS()
class BLUEPRINTGRAPHTOOLS_API UBlueprintGraphToolsLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:

	/**
	 * Add a node of the given class to a graph.
	 * Calls CreateNewGuid, PostPlacedNewNode, AllocateDefaultPins automatically.
	 * Returns the new node, or nullptr on failure.
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static UEdGraphNode* AddNodeToGraph(UEdGraph* Graph, UClass* NodeClass,
	                                    int32 NodePosX = 0, int32 NodePosY = 0);

	/**
	 * Set the function reference on a K2Node_CallFunction node.
	 * ClassPath must be a full script path, e.g. "/Script/Engine.KismetSystemLibrary".
	 * Reconstructs the node (rebuilds pins) after setting the reference.
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static bool SetCallFunctionReference(UEdGraphNode* Node, const FString& ClassPath,
	                                     FName FunctionName);

	/**
	 * Connect two pins on (possibly different) nodes by pin name.
	 * Pin name comparison is case-insensitive.
	 * Returns true if the connection was made.
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static bool ConnectPinsByName(UEdGraphNode* FromNode, FName FromPinName,
	                              UEdGraphNode* ToNode,   FName ToPinName);

	/**
	 * Add a user-defined input pin to a function entry node (K2Node_FunctionEntry).
	 * Direction 0 = EGPD_Input, 1 = EGPD_Output (use 1 for entry-node outputs = function inputs).
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static bool AddFunctionInput(UEdGraphNode* EntryNode, FName PinName,
	                             const FEdGraphPinType& PinType, int32 Direction = 1);

	/**
	 * Return a list of all pin names on the node.
	 * Useful from Python to discover which pin names to use for ConnectPinsByName.
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static TArray<FString> GetNodePinNames(UEdGraphNode* Node);

	/**
	 * Return all nodes in a graph.
	 * Works around the Python-protected graph.Nodes property.
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static TArray<UEdGraphNode*> GetGraphNodes(UEdGraph* Graph);

	/**
	 * Set a variable reference on a K2Node_VariableGet or K2Node_VariableSet node.
	 * VarName is the variable's member name. OwnerClass is the Blueprint's generated class
	 * (can be nullptr — falls back to self-context name lookup, resolves at compile time).
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static bool SetVariableReference(UEdGraphNode* Node, UClass* OwnerClass, FName VarName);

	/**
	 * Return the names of all member variables declared on a Blueprint (NewVariables).
	 * Does not require the Blueprint to be compiled.
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static TArray<FString> GetBlueprintVariableNames(UBlueprint* Blueprint);

	/**
	 * Set the DefaultValue string on a Blueprint member variable (FBPVariableDescription).
	 * Works before the Blueprint is compiled. Returns false if the variable is not found.
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static bool SetVariableDefaultValue(UBlueprint* Blueprint, FName VarName,
	                                    const FString& DefaultValue);

	/**
	 * Set a variable reference AND immediately create the correct pins using a
	 * caller-supplied pin type. Works before the Blueprint is compiled.
	 * For Get nodes: creates one output pin. For Set nodes: creates exec + value pins.
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static bool SetVariableReferenceByType(UEdGraphNode* Node, FName VarName,
	                                       const FEdGraphPinType& VarType);

	/**
	 * Like SetVariableReferenceByType but accepts the type as a plain string
	 * ("int", "float", "bool", "string", "vector") and builds FEdGraphPinType
	 * entirely in C++ — avoids Python-to-C++ struct marshalling issues.
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static bool SetVariableReferenceByTypeName(UEdGraphNode* Node, FName VarName,
	                                           const FString& TypeName);

	/**
	 * Spawn a properly-initialised Get or Set variable node and add it to the graph.
	 * Creates UK2Node_VariableGet / UK2Node_VariableSet directly (typed),
	 * sets VariableReference via SetSelfMember, then calls AllocateDefaultPins()
	 * so pins are built from the compiled Blueprint class.
	 * The Blueprint must be compiled at least once before calling this.
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static UEdGraphNode* AddVariableNodeToGraph(UEdGraph* Graph, FName VarName,
	                                            bool bIsSet,
	                                            int32 NodePosX = 0,
	                                            int32 NodePosY = 0);

	/**
	 * Set the DefaultValue string on a pin identified by name.
	 * UEdGraphPin is NOT a UObject, so Python cannot access pin objects directly.
	 * This method bridges the gap: finds the pin by name and sets its default value.
	 * Pin name comparison is case-insensitive.
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static bool SetPinDefaultValue(UEdGraphNode* Node, FName PinName,
	                               const FString& DefaultValue);

	/**
	 * Set the position of a node in the graph editor.
	 * Directly sets NodePosX and NodePosY on the node.
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static bool SetNodePosition(UEdGraphNode* Node, int32 X, int32 Y);

	/**
	 * Return the Event Graph (UberGraphPages[0]) of a Blueprint.
	 * Python cannot access UbergraphPages directly (protected property).
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static UEdGraph* GetEventGraph(UBlueprint* Blueprint);

	/**
	 * Remove a member variable from a Blueprint by name.
	 * Uses FBlueprintEditorUtils::RemoveMemberVariable.
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static bool RemoveMemberVariable(UBlueprint* Blueprint, FName VarName);

	/**
	 * Find an existing event node in a graph by its event function name
	 * (e.g. "ReceiveBeginPlay", "ReceiveTick").
	 * Scans all K2Node_Event nodes and matches on EventReference.MemberName.
	 * Returns nullptr if not found.
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static UEdGraphNode* FindEventNode(UEdGraph* Graph, FName EventFunctionName);

	/**
	 * Set the EventReference on a K2Node_Event node.
	 * ClassPath is the owning class (e.g. "/Script/Engine.Actor").
	 * FunctionName is the UE internal name (e.g. "ReceiveBeginPlay").
	 * Reconstructs the node after setting the reference so pins are correct.
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static bool SetEventReference(UEdGraphNode* Node, const FString& ClassPath,
	                              FName FunctionName);

	// ── Node Bounds (position + estimated size) ────────────────────────────

	/**
	 * Return the bounding box of a node as "x|y|w|h".
	 * Position is read from NodePosX/NodePosY.
	 * Height uses UEdGraphSchema_K2::EstimateNodeHeight (pin-count-aware).
	 * Width is estimated from title length and pin name widths.
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static FString GetNodeBounds(UEdGraphNode* Node);

	/**
	 * Return bounding boxes for ALL nodes in a graph.
	 * Each entry: "x|y|w|h"  (same order as Graph->Nodes).
	 * Single batch call to avoid per-node Python↔C++ overhead.
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static TArray<FString> GetAllNodeBounds(UEdGraph* Graph);

	// ── Graph Visualization ─────────────────────────────────────────────────

	/**
	 * Return the UClass name of a node (e.g. "K2Node_CallFunction").
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static FString GetNodeClassName(UEdGraphNode* Node);

	/**
	 * Return the display title of a node as shown in the Blueprint editor.
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static FString GetNodeTitle(UEdGraphNode* Node);

	/**
	 * Return detailed pin information for a node.
	 * Each entry is encoded as: "name|direction|type|default_value"
	 * direction: "I" = input, "O" = output.
	 * type: the pin category string (e.g. "exec", "bool", "int", "float", "real", "string", "struct").
	 * default_value: the pin's DefaultValue (empty string if none).
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static TArray<FString> GetPinInfo(UEdGraphNode* Node);

	/**
	 * Return all pin connections originating from this node.
	 * Each entry: "src_pin|target_node_index|target_pin"
	 * target_node_index is the position in Graph->Nodes of the linked node.
	 * Returns empty array if node is null or has no connections.
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static TArray<FString> GetPinConnections(UEdGraphNode* Node);

	/**
	 * Return all pins in the same graph that can legally connect to the given pin.
	 * Uses the K2 schema's CanCreateConnection() for authoritative compatibility checks.
	 * Each entry: "node_index|node_title|pin_name|pin_direction|pin_type"
	 * node_index matches Graph->Nodes position.
	 */
	UFUNCTION(BlueprintCallable, Category = "BlueprintGraphTools")
	static TArray<FString> GetCompatiblePins(UEdGraphNode* SourceNode, FName SourcePinName);
};
