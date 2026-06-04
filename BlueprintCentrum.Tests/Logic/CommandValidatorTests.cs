namespace BlueprintCentrum.Tests.Logic;

public class CommandValidatorTests
{
    [Fact]
    public void NoWarnings_ForValidCommands()
    {
        var cmds = new[] { "START", "CREATE BLUEPRINT MyBP", "COMPILE" };
        var warnings = CommandValidator.Validate(cmds, "Cube,Sphere,Cylinder");
        Assert.Empty(warnings);
    }

    [Fact]
    public void UnknownPrefix_ProducesWarning()
    {
        var cmds = new[] { "ATTACH MESH MyCube Wall" };
        var warnings = CommandValidator.Validate(cmds, "Cube");
        Assert.Single(warnings);
        Assert.Contains("ATTACH", warnings[0].Reason);
    }

    [Fact]
    public void AddComponent_WrongArgCount_ProducesWarning()
    {
        // ADD COMPONENT StaticMesh Cube MyCube — 3 args instead of 2
        var cmds = new[] { "ADD COMPONENT StaticMesh Cube MyCube" };
        var warnings = CommandValidator.Validate(cmds, "Cube");
        Assert.Single(warnings);
        Assert.Contains("2 arguments", warnings[0].Reason);
    }

    [Fact]
    public void AddComponent_CorrectArgCount_NoWarning()
    {
        var cmds = new[] { "ADD COMPONENT StaticMesh MyCube" };
        var warnings = CommandValidator.Validate(cmds, "Cube");
        Assert.Empty(warnings);
    }

    [Fact]
    public void SetMesh_UnknownMesh_ProducesWarning()
    {
        var cmds = new[] { "SET MESH MyCube InvertedPyramid" };
        var warnings = CommandValidator.Validate(cmds, "Cube,Sphere");
        Assert.Single(warnings);
        Assert.Contains("InvertedPyramid", warnings[0].Reason);
    }

    [Fact]
    public void SetMesh_KnownMesh_NoWarning()
    {
        var cmds = new[] { "SET MESH MyCube Cube" };
        var warnings = CommandValidator.Validate(cmds, "Cube,Sphere");
        Assert.Empty(warnings);
    }

    [Fact]
    public void SetMesh_EmptyMeshList_NoWarning()
    {
        // Unreal offline — mesh list is empty — must not produce false positive
        var cmds = new[] { "SET MESH MyCube AnythingAtAll" };
        var warnings = CommandValidator.Validate(cmds, "");
        Assert.Empty(warnings);
    }

    [Fact]
    public void MultipleIssues_AllReported()
    {
        var cmds = new[]
        {
            "ATTACH MESH x y",                         // unknown
            "ADD COMPONENT StaticMesh Cube MyCube",    // wrong arg count
            "SET MESH MyCube Ghost",                   // unknown mesh
        };
        var warnings = CommandValidator.Validate(cmds, "Cube,Sphere");
        Assert.Equal(3, warnings.Length);
    }
}
