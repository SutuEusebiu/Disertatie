#include "BlueprintGraphToolsLibrary.h"

#include "EdGraph/EdGraph.h"
#include "EdGraph/EdGraphNode.h"
#include "EdGraph/EdGraphPin.h"
#include "EdGraphSchema_K2.h"
#include "K2Node_CallFunction.h"
#include "K2Node_EditablePinBase.h"
#include "K2Node_Event.h"
#include "K2Node_Variable.h"
#include "K2Node_VariableGet.h"
#include "K2Node_VariableSet.h"
#include "Engine/Blueprint.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "UObject/UObjectGlobals.h"
#include "UObject/Package.h"


// ─────────────────────────────────────────────────────────────────────────────
//  Helpers
// ─────────────────────────────────────────────────────────────────────────────

static const UEdGraphSchema_K2* GetK2Schema(UEdGraph* Graph)
{
	if (!Graph) return nullptr;
	return Cast<UEdGraphSchema_K2>(Graph->GetSchema());
}


// ─────────────────────────────────────────────────────────────────────────────
//  AddNodeToGraph
// ─────────────────────────────────────────────────────────────────────────────

UEdGraphNode* UBlueprintGraphToolsLibrary::AddNodeToGraph(
	UEdGraph* Graph, UClass* NodeClass, int32 NodePosX, int32 NodePosY)
{
	if (!Graph || !NodeClass) return nullptr;
	if (!NodeClass->IsChildOf(UEdGraphNode::StaticClass())) return nullptr;

	Graph->Modify();

	UEdGraphNode* Node = NewObject<UEdGraphNode>(Graph, NodeClass);
	if (!Node) return nullptr;

	Node->CreateNewGuid();
	Node->NodePosX = NodePosX;
	Node->NodePosY = NodePosY;

	// AddNode registers the node in Graph->Nodes and calls OnNodeAdded
	Graph->AddNode(Node, /*bFromUI=*/false, /*bSelectNewNode=*/false);

	Node->PostPlacedNewNode();
	Node->AllocateDefaultPins();

	return Node;
}


// ─────────────────────────────────────────────────────────────────────────────
//  SetCallFunctionReference
// ─────────────────────────────────────────────────────────────────────────────

bool UBlueprintGraphToolsLibrary::SetCallFunctionReference(
	UEdGraphNode* Node, const FString& ClassPath, FName FunctionName)
{
	UK2Node_CallFunction* CallNode = Cast<UK2Node_CallFunction>(Node);
	if (!CallNode) return false;

	UClass* FunctionClass = LoadClass<UObject>(nullptr, *ClassPath);
	if (!FunctionClass) return false;

	UFunction* Function = FunctionClass->FindFunctionByName(FunctionName);
	if (!Function) return false;

	CallNode->SetFromFunction(Function);
	CallNode->ReconstructNode();
	return true;
}


// ─────────────────────────────────────────────────────────────────────────────
//  ConnectPinsByName
// ─────────────────────────────────────────────────────────────────────────────

bool UBlueprintGraphToolsLibrary::ConnectPinsByName(
	UEdGraphNode* FromNode, FName FromPinName,
	UEdGraphNode* ToNode,   FName ToPinName)
{
	if (!FromNode || !ToNode) return false;

	// Direction-aware pin search: prefer Output on the source node, Input on the target.
	// Falls back to any direction so exec pins (which have no direction ambiguity) still match.
	auto FindPin = [](UEdGraphNode* N, FName Name, EEdGraphPinDirection Preferred) -> UEdGraphPin*
	{
		FString NameLower = Name.ToString().ToLower();
		UEdGraphPin* Fallback = nullptr;
		for (UEdGraphPin* P : N->Pins)
		{
			if (!P || P->PinName.ToString().ToLower() != NameLower) continue;
			if (P->Direction == Preferred) return P;   // exact direction match
			if (!Fallback) Fallback = P;               // remember first any-direction match
		}
		return Fallback;
	};

	UEdGraphPin* OutPin = FindPin(FromNode, FromPinName, EGPD_Output);
	UEdGraphPin* InPin  = FindPin(ToNode,   ToPinName,   EGPD_Input);

	if (!OutPin || !InPin) return false;

	UEdGraph* Graph = FromNode->GetGraph();
	const UEdGraphSchema_K2* Schema = GetK2Schema(Graph);
	if (!Schema) return false;

	return Schema->TryCreateConnection(OutPin, InPin);
}


// ─────────────────────────────────────────────────────────────────────────────
//  AddFunctionInput
// ─────────────────────────────────────────────────────────────────────────────

bool UBlueprintGraphToolsLibrary::AddFunctionInput(
	UEdGraphNode* EntryNode, FName PinName,
	const FEdGraphPinType& PinType, int32 Direction)
{
	UK2Node_EditablePinBase* EditableNode = Cast<UK2Node_EditablePinBase>(EntryNode);
	if (!EditableNode) return false;

	EEdGraphPinDirection Dir = (Direction == 0) ? EGPD_Input : EGPD_Output;
	UEdGraphPin* NewPin = EditableNode->CreateUserDefinedPin(PinName, PinType, Dir);
	if (!NewPin) return false;

	EditableNode->ReconstructNode();
	return true;
}


// ─────────────────────────────────────────────────────────────────────────────
//  GetNodePinNames
// ─────────────────────────────────────────────────────────────────────────────

TArray<FString> UBlueprintGraphToolsLibrary::GetNodePinNames(UEdGraphNode* Node)
{
	TArray<FString> Names;
	if (!Node) return Names;
	for (UEdGraphPin* P : Node->Pins)
	{
		if (P) Names.Add(P->PinName.ToString());
	}
	return Names;
}


// ─────────────────────────────────────────────────────────────────────────────
//  GetGraphNodes
// ─────────────────────────────────────────────────────────────────────────────

TArray<UEdGraphNode*> UBlueprintGraphToolsLibrary::GetGraphNodes(UEdGraph* Graph)
{
	if (!Graph) return {};
	return Graph->Nodes;
}


// ─────────────────────────────────────────────────────────────────────────────
//  GetBlueprintVariableNames
// ─────────────────────────────────────────────────────────────────────────────

TArray<FString> UBlueprintGraphToolsLibrary::GetBlueprintVariableNames(UBlueprint* Blueprint)
{
	TArray<FString> Names;
	if (!Blueprint) return Names;
	for (const FBPVariableDescription& Var : Blueprint->NewVariables)
	{
		Names.Add(Var.VarName.ToString());
	}
	return Names;
}


// ─────────────────────────────────────────────────────────────────────────────
//  SetVariableDefaultValue
// ─────────────────────────────────────────────────────────────────────────────

bool UBlueprintGraphToolsLibrary::SetVariableDefaultValue(
	UBlueprint* Blueprint, FName VarName, const FString& DefaultValue)
{
	if (!Blueprint) return false;
	for (FBPVariableDescription& Var : Blueprint->NewVariables)
	{
		if (Var.VarName == VarName)
		{
			Blueprint->Modify();
			Var.DefaultValue = DefaultValue;
			return true;
		}
	}
	return false;
}


// ─────────────────────────────────────────────────────────────────────────────
//  SetVariableReferenceByType
// ─────────────────────────────────────────────────────────────────────────────

bool UBlueprintGraphToolsLibrary::SetVariableReferenceByType(
	UEdGraphNode* Node, FName VarName, const FEdGraphPinType& VarType)
{
	UK2Node_Variable* VarNode = Cast<UK2Node_Variable>(Node);
	if (!VarNode) return false;

	VarNode->Modify();
	VarNode->VariableReference.SetSelfMember(VarName);

	// Compile blueprint so skeleton class is ready, then let UE rebuild pins
	UEdGraph* Graph = VarNode->GetGraph();
	if (Graph)
	{
		UBlueprint* BP = FBlueprintEditorUtils::FindBlueprintForGraph(Graph);
		if (BP)
		{
			FKismetEditorUtilities::CompileBlueprint(BP, EBlueprintCompileOptions::SkipSave);
		}
	}

	VarNode->ReconstructNode();
	return true;
}


// ─────────────────────────────────────────────────────────────────────────────
//  SetVariableReferenceByTypeName
// ─────────────────────────────────────────────────────────────────────────────

bool UBlueprintGraphToolsLibrary::SetVariableReferenceByTypeName(
	UEdGraphNode* Node, FName VarName, const FString& TypeName)
{
	UK2Node_Variable* VarNode = Cast<UK2Node_Variable>(Node);
	if (!VarNode) return false;

	// Build FEdGraphPinType entirely in C++ from a plain type-name string.
	// This avoids Python→C++ struct-marshalling issues with FEdGraphPinType.
	FEdGraphPinType PinType;
	const FString Lower = TypeName.ToLower();

	if (Lower == TEXT("int"))
	{
		PinType.PinCategory = UEdGraphSchema_K2::PC_Int;
	}
	else if (Lower == TEXT("float"))
	{
		PinType.PinCategory    = UEdGraphSchema_K2::PC_Real;
		PinType.PinSubCategory = FName(TEXT("float"));
	}
	else if (Lower == TEXT("bool"))
	{
		PinType.PinCategory = UEdGraphSchema_K2::PC_Boolean;
	}
	else if (Lower == TEXT("string"))
	{
		PinType.PinCategory = UEdGraphSchema_K2::PC_String;
	}
	else if (Lower == TEXT("vector"))
	{
		PinType.PinCategory          = UEdGraphSchema_K2::PC_Struct;
		PinType.PinSubCategoryObject = TBaseStructure<FVector>::Get();
	}
	else
	{
		return false; // unknown type
	}

	VarNode->Modify();
	VarNode->VariableReference.SetSelfMember(VarName);

	// Compile blueprint so skeleton class is ready, then let UE rebuild pins
	UEdGraph* Graph = VarNode->GetGraph();
	if (Graph)
	{
		UBlueprint* BP = FBlueprintEditorUtils::FindBlueprintForGraph(Graph);
		if (BP)
		{
			FKismetEditorUtilities::CompileBlueprint(BP, EBlueprintCompileOptions::SkipSave);
		}
	}

	VarNode->ReconstructNode();
	return true;
}


// ─────────────────────────────────────────────────────────────────────────────
//  SetVariableReference
// ─────────────────────────────────────────────────────────────────────────────

bool UBlueprintGraphToolsLibrary::SetVariableReference(
	UEdGraphNode* Node, UClass* OwnerClass, FName VarName)
{
	UK2Node_Variable* VarNode = Cast<UK2Node_Variable>(Node);
	if (!VarNode) return false;

	VarNode->Modify();
	VarNode->VariableReference.SetSelfMember(VarName);

	// Ensure skeleton class is up-to-date, then let UE rebuild pins properly
	UEdGraph* Graph = VarNode->GetGraph();
	if (Graph)
	{
		UBlueprint* BP = FBlueprintEditorUtils::FindBlueprintForGraph(Graph);
		if (BP)
		{
			FKismetEditorUtilities::CompileBlueprint(BP, EBlueprintCompileOptions::SkipSave);
		}
	}

	VarNode->ReconstructNode();
	return true;
}


// ─────────────────────────────────────────────────────────────────────────────
//  AddVariableNodeToGraph
// ─────────────────────────────────────────────────────────────────────────────

UEdGraphNode* UBlueprintGraphToolsLibrary::AddVariableNodeToGraph(
	UEdGraph* Graph, FName VarName, bool bIsSet, int32 NodePosX, int32 NodePosY)
{
	if (!Graph) return nullptr;

	UBlueprint* Blueprint = FBlueprintEditorUtils::FindBlueprintForGraph(Graph);
	if (!Blueprint) return nullptr;

	// Verify variable exists
	bool bVarFound = false;
	for (const FBPVariableDescription& Var : Blueprint->NewVariables)
	{
		if (Var.VarName == VarName)
		{
			bVarFound = true;
			break;
		}
	}
	if (!bVarFound) return nullptr;

	// Ensure skeleton class is up-to-date so AllocateDefaultPins works
	FBlueprintEditorUtils::RefreshAllNodes(Blueprint);
	FKismetEditorUtilities::CompileBlueprint(Blueprint, EBlueprintCompileOptions::SkipSave);

	Graph->Modify();

	UK2Node_Variable* VarNode = nullptr;
	if (bIsSet)
		VarNode = NewObject<UK2Node_VariableSet>(Graph);
	else
		VarNode = NewObject<UK2Node_VariableGet>(Graph);

	if (!VarNode) return nullptr;

	// Set variable reference — resolves via skeleton class at compile time
	VarNode->VariableReference.SetSelfMember(VarName);

	VarNode->NodePosX = NodePosX;
	VarNode->NodePosY = NodePosY;
	VarNode->SetFlags(RF_Transactional);
	VarNode->CreateNewGuid();

	Graph->Nodes.Add(VarNode);

	// Let UE create pins with full metadata (friendly names, tooltips, types)
	VarNode->AllocateDefaultPins();

	return VarNode;
}


// ─────────────────────────────────────────────────────────────────────────────
//  SetPinDefaultValue
// ─────────────────────────────────────────────────────────────────────────────

bool UBlueprintGraphToolsLibrary::SetPinDefaultValue(
	UEdGraphNode* Node, FName PinName, const FString& DefaultValue)
{
	if (!Node) return false;

	FString NameLower = PinName.ToString().ToLower();
	UEdGraphPin* FoundPin = nullptr;
	for (UEdGraphPin* P : Node->Pins)
	{
		if (P && P->PinName.ToString().ToLower() == NameLower)
		{
			FoundPin = P;
			break;
		}
	}
	if (!FoundPin) return false;

	const UEdGraphSchema* Schema = Node->GetGraph() ? Node->GetGraph()->GetSchema() : nullptr;
	if (Schema)
	{
		Schema->TrySetDefaultValue(*FoundPin, DefaultValue);
	}
	else
	{
		FoundPin->DefaultValue = DefaultValue;
	}

	Node->PinDefaultValueChanged(FoundPin);
	return true;
}


// ─────────────────────────────────────────────────────────────────────────────
//  SetNodePosition
// ─────────────────────────────────────────────────────────────────────────────

bool UBlueprintGraphToolsLibrary::SetNodePosition(
	UEdGraphNode* Node, int32 X, int32 Y)
{
	if (!Node) return false;

	Node->Modify();
	Node->NodePosX = X;
	Node->NodePosY = Y;
	return true;
}


// ─────────────────────────────────────────────────────────────────────────────
//  GetEventGraph
// ─────────────────────────────────────────────────────────────────────────────

UEdGraph* UBlueprintGraphToolsLibrary::GetEventGraph(UBlueprint* Blueprint)
{
	if (!Blueprint) return nullptr;

	// UbergraphPages is the array that holds the Event Graph(s)
	if (Blueprint->UbergraphPages.Num() > 0)
	{
		return Blueprint->UbergraphPages[0];
	}
	return nullptr;
}


// ─────────────────────────────────────────────────────────────────────────────
//  RemoveMemberVariable
// ─────────────────────────────────────────────────────────────────────────────

bool UBlueprintGraphToolsLibrary::RemoveMemberVariable(
	UBlueprint* Blueprint, FName VarName)
{
	if (!Blueprint) return false;

	// Check if the variable exists first
	bool bFound = false;
	for (const FBPVariableDescription& Var : Blueprint->NewVariables)
	{
		if (Var.VarName == VarName)
		{
			bFound = true;
			break;
		}
	}
	if (!bFound) return false;

	FBlueprintEditorUtils::RemoveMemberVariable(Blueprint, VarName);
	return true;
}


// ─────────────────────────────────────────────────────────────────────────────
//  FindEventNode
// ─────────────────────────────────────────────────────────────────────────────

UEdGraphNode* UBlueprintGraphToolsLibrary::FindEventNode(
	UEdGraph* Graph, FName EventFunctionName)
{
	if (!Graph) return nullptr;

	for (UEdGraphNode* Node : Graph->Nodes)
	{
		UK2Node_Event* EventNode = Cast<UK2Node_Event>(Node);
		if (!EventNode) continue;

		// Check EventReference.MemberName
		FName MemberName = EventNode->EventReference.GetMemberName();
		if (MemberName == EventFunctionName)
		{
			return EventNode;
		}

		// Also check CustomFunctionName (some events store it here)
		if (EventNode->CustomFunctionName == EventFunctionName.ToString())
		{
			return EventNode;
		}
	}
	return nullptr;
}


// ─────────────────────────────────────────────────────────────────────────────
//  SetEventReference
// ─────────────────────────────────────────────────────────────────────────────

bool UBlueprintGraphToolsLibrary::SetEventReference(
	UEdGraphNode* Node, const FString& ClassPath, FName FunctionName)
{
	UK2Node_Event* EventNode = Cast<UK2Node_Event>(Node);
	if (!EventNode) return false;

	UClass* EventClass = LoadClass<UObject>(nullptr, *ClassPath);
	if (!EventClass) return false;

	UFunction* Function = EventClass->FindFunctionByName(FunctionName);
	if (!Function) return false;

	EventNode->Modify();
	EventNode->EventReference.SetExternalMember(FunctionName, EventClass);
	EventNode->ReconstructNode();
	return true;
}


// ─────────────────────────────────────────────────────────────────────────────
//  Node bounds helpers (position + estimated size)
// ─────────────────────────────────────────────────────────────────────────────

/** Estimate node width from title length and pin name widths. */
static float EstimateNodeWidth(UEdGraphNode* Node)
{
	if (!Node) return 150.0f;

	// Title contributes to width
	FString Title = Node->GetNodeTitle(ENodeTitleType::FullTitle).ToString();
	float TitleWidth = Title.Len() * 7.5f + 40.0f; // char width + padding

	// Pin names contribute to width: left side (inputs) and right side (outputs)
	float LeftWidth = 0.0f;
	float RightWidth = 0.0f;
	for (UEdGraphPin* Pin : Node->Pins)
	{
		if (!Pin) continue;
		float PinWidth = Pin->PinName.ToString().Len() * 7.0f + 30.0f; // name + icon
		if (Pin->Direction == EGPD_Input)
			LeftWidth = FMath::Max(LeftWidth, PinWidth);
		else
			RightWidth = FMath::Max(RightWidth, PinWidth);
	}
	float PinsWidth = LeftWidth + RightWidth + 24.0f; // gap between columns

	return FMath::Max(150.0f, FMath::Max(TitleWidth, PinsWidth));
}

/** Build "x|y|w|h" string for a single node. */
static FString BuildNodeBoundsString(UEdGraphNode* Node)
{
	if (!Node) return TEXT("0|0|150|48");

	int32 X = Node->NodePosX;
	int32 Y = Node->NodePosY;

	// Height: base height + per-pin height (max of input/output pin counts)
	int32 NumInputs = 0, NumOutputs = 0;
	for (UEdGraphPin* Pin : Node->Pins)
	{
		if (!Pin) continue;
		if (Pin->Direction == EGPD_Input) ++NumInputs;
		else ++NumOutputs;
	}
	int32 MaxPins = FMath::Max(NumInputs, NumOutputs);
	float H = 48.0f + MaxPins * 24.0f;

	float W = EstimateNodeWidth(Node);

	return FString::Printf(TEXT("%d|%d|%d|%d"), X, Y, FMath::CeilToInt32(W), FMath::CeilToInt32(H));
}


FString UBlueprintGraphToolsLibrary::GetNodeBounds(UEdGraphNode* Node)
{
	return BuildNodeBoundsString(Node);
}


TArray<FString> UBlueprintGraphToolsLibrary::GetAllNodeBounds(UEdGraph* Graph)
{
	TArray<FString> Result;
	if (!Graph) return Result;

	Result.Reserve(Graph->Nodes.Num());
	for (UEdGraphNode* Node : Graph->Nodes)
	{
		Result.Add(BuildNodeBoundsString(Node));
	}
	return Result;
}


// ─────────────────────────────────────────────────────────────────────────────
//  GetNodeClassName
// ─────────────────────────────────────────────────────────────────────────────

FString UBlueprintGraphToolsLibrary::GetNodeClassName(UEdGraphNode* Node)
{
	if (!Node) return TEXT("");
	return Node->GetClass()->GetName();
}


// ─────────────────────────────────────────────────────────────────────────────
//  GetNodeTitle
// ─────────────────────────────────────────────────────────────────────────────

FString UBlueprintGraphToolsLibrary::GetNodeTitle(UEdGraphNode* Node)
{
	if (!Node) return TEXT("");
	return Node->GetNodeTitle(ENodeTitleType::FullTitle).ToString();
}


// ─────────────────────────────────────────────────────────────────────────────
//  GetPinInfo
// ─────────────────────────────────────────────────────────────────────────────

TArray<FString> UBlueprintGraphToolsLibrary::GetPinInfo(UEdGraphNode* Node)
{
	TArray<FString> Result;
	if (!Node) return Result;

	for (UEdGraphPin* P : Node->Pins)
	{
		if (!P) continue;

		FString Dir = (P->Direction == EGPD_Input) ? TEXT("I") : TEXT("O");
		FString Type = P->PinType.PinCategory.ToString();
		FString Default = P->DefaultValue;

		// Format: name|direction|type|default_value
		Result.Add(FString::Printf(TEXT("%s|%s|%s|%s"),
			*P->PinName.ToString(), *Dir, *Type, *Default));
	}
	return Result;
}


// ─────────────────────────────────────────────────────────────────────────────
//  GetPinConnections
// ─────────────────────────────────────────────────────────────────────────────

TArray<FString> UBlueprintGraphToolsLibrary::GetPinConnections(UEdGraphNode* Node)
{
	TArray<FString> Result;
	if (!Node) return Result;

	UEdGraph* Graph = Node->GetGraph();
	if (!Graph) return Result;

	for (UEdGraphPin* P : Node->Pins)
	{
		if (!P) continue;

		for (UEdGraphPin* Linked : P->LinkedTo)
		{
			if (!Linked || !Linked->GetOwningNode()) continue;

			// Find the index of the linked node in Graph->Nodes
			int32 TargetIndex = Graph->Nodes.IndexOfByKey(Linked->GetOwningNode());
			if (TargetIndex == INDEX_NONE) continue;

			// Format: src_pin|target_node_index|target_pin
			Result.Add(FString::Printf(TEXT("%s|%d|%s"),
				*P->PinName.ToString(), TargetIndex, *Linked->PinName.ToString()));
		}
	}
	return Result;
}


// ─────────────────────────────────────────────────────────────────────────────
//  GetCompatiblePins
// ─────────────────────────────────────────────────────────────────────────────

TArray<FString> UBlueprintGraphToolsLibrary::GetCompatiblePins(
	UEdGraphNode* SourceNode, FName SourcePinName)
{
	TArray<FString> Result;
	if (!SourceNode) return Result;

	// Find the source pin
	UEdGraphPin* SrcPin = nullptr;
	FString NameLower = SourcePinName.ToString().ToLower();
	for (UEdGraphPin* P : SourceNode->Pins)
	{
		if (P && P->PinName.ToString().ToLower() == NameLower)
		{
			SrcPin = P;
			break;
		}
	}
	if (!SrcPin) return Result;

	UEdGraph* Graph = SourceNode->GetGraph();
	if (!Graph) return Result;

	const UEdGraphSchema_K2* Schema = GetK2Schema(Graph);
	if (!Schema) return Result;

	// Iterate every pin on every node in the graph
	for (int32 Idx = 0; Idx < Graph->Nodes.Num(); ++Idx)
	{
		UEdGraphNode* CandidateNode = Graph->Nodes[Idx];
		if (!CandidateNode || CandidateNode == SourceNode) continue;

		for (UEdGraphPin* CandPin : CandidateNode->Pins)
		{
			if (!CandPin) continue;
			// Skip same-direction pins (output can only connect to input)
			if (CandPin->Direction == SrcPin->Direction) continue;

			// Ask the schema if this connection is legal
			FPinConnectionResponse Resp = Schema->CanCreateConnection(SrcPin, CandPin);
			if (Resp.Response == CONNECT_RESPONSE_MAKE ||
			    Resp.Response == CONNECT_RESPONSE_BREAK_OTHERS_A ||
			    Resp.Response == CONNECT_RESPONSE_BREAK_OTHERS_B ||
			    Resp.Response == CONNECT_RESPONSE_BREAK_OTHERS_AB)
			{
				FString Dir = (CandPin->Direction == EGPD_Input) ? TEXT("I") : TEXT("O");
				FString Type = CandPin->PinType.PinCategory.ToString();
				FString Title = CandidateNode->GetNodeTitle(ENodeTitleType::FullTitle).ToString();

				Result.Add(FString::Printf(TEXT("%d|%s|%s|%s|%s"),
					Idx, *Title, *CandPin->PinName.ToString(), *Dir, *Type));
			}
		}
	}
	return Result;
}
