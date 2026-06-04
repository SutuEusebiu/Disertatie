// TypeScript mirror of the .NET SessionState — camelCase matches ASP.NET Core minimal API JSON defaults

export interface SessionPin {
  name: string
  type: string
}

export interface SessionNode {
  label:    string
  nodeType: string
  pins:     SessionPin[]
}

export interface SessionFunction {
  name:  string
  nodes: Record<string, SessionNode>
}

export interface SessionBlueprint {
  name:      string
  functions: Record<string, SessionFunction>
}

export interface SessionState {
  activeBlueprint: string | null
  activeFunction:  string | null
  blueprints:      Record<string, SessionBlueprint>
}
