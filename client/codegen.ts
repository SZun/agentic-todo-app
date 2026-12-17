// client/codegen.ts — use verbatim
import type { CodegenConfig } from "@graphql-codegen/cli";

const config: CodegenConfig = {
	schema: "../server/schema.graphql",
	documents: ["src/lib/graphql/operations.graphql"],
	generates: {
		"src/lib/graphql/generated.ts": {
			// NOTE: codegen v8 deprecates the `typescript` plugin for single-file
			// client setups (it duplicates enum/input declarations); use
			// typescript-operations alone. `enumType: "native"` keeps Priority as a
			// runtime TypeScript enum (the v6+ default is a string-literal union).
			plugins: ["typescript-operations"],
			config: {
				enumType: "native",
				// Strawberry custom scalars map to string on the client
				scalars: {
					UUID: "string",
					Date: "string",
					DateTime: "string",
				},
			},
		},
	},
};

export default config;
