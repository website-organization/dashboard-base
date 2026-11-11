export interface AdminTestDefinition {
  id: string;
  name: string;
  group: string;
  group_name: string;
  kind: "EXAMPLE" | "PROPERTY";
}
