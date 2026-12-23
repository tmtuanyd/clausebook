import type { Metadata } from "next";

import { CopyBlock } from "@/components/copy-block";

export const metadata: Metadata = {
  title: "Connect",
  description: "Use the contract search from an MCP client.",
};

const tools = [
  ["list_contracts", "The contracts in the collection, with their ids."],
  ["search_contracts", "The passages for a question, with clause, page and position."],
  ["get_passage", "The full text of one passage."],
  ["check_quote", "Whether a quote is in a contract word for word, and on which page."],
] as const;

export default function Page() {
  return (
    <div className="mx-auto w-full max-w-[48rem] px-5 pt-8 pb-20 lg:px-8 lg:pt-12">
      <h1 className="max-w-[24ch] font-serif text-xl font-semibold tracking-[-0.012em] lg:text-2xl">
        Use the contracts from your own assistant
      </h1>
      <p className="mt-4 text-ink-soft">
        The search is also a server for the Model Context Protocol. Your assistant writes the
        answer, and can check its own quotes against the source before it shows them.
      </p>

      <h2 className="mt-12 mb-3 font-serif text-xl font-semibold">Tools</h2>
      <dl className="border-t border-rule">
        {tools.map(([name, purpose]) => (
          <div
            key={name}
            className="grid gap-x-6 border-b border-rule py-3 sm:grid-cols-[12rem_1fr]"
          >
            <dt className="font-mono text-sm">{name}</dt>
            <dd className="text-sm text-ink-soft">{purpose}</dd>
          </div>
        ))}
      </dl>

      <h2 className="mt-12 mb-3 font-serif text-xl font-semibold">On your own computer</h2>
      <p className="mb-4">
        Set up the project as the README describes, then run this in its <code>api</code> folder.
        The client starts the server itself.
      </p>
      <CopyBlock text='claude mcp add clausebook -- uv run --directory "$PWD" python -m clausebook.mcp_server' />
      <p className="mt-6 mb-4">For a client that is set up with a file:</p>
      <CopyBlock
        text={JSON.stringify(
          {
            mcpServers: {
              clausebook: {
                command: "uv",
                args: [
                  "run",
                  "--directory",
                  "/path/to/clausebook/api",
                  "python",
                  "-m",
                  "clausebook.mcp_server",
                ],
              },
            },
          },
          null,
          2,
        )}
      />

      <h2 className="mt-12 mb-3 font-serif text-xl font-semibold">Over HTTP</h2>
      <p className="mb-4">
        A running API serves the same tools at <code>/mcp/</code>. Its own host name has to be
        listed in <code>MCP_ALLOWED_HOSTS</code>.
      </p>
      <CopyBlock text="claude mcp add --transport http clausebook http://127.0.0.1:4115/mcp/" />
      <p className="mt-6 text-sm text-ink-soft">
        Only the prepared collection is available here. Uploads belong to one browser and are never
        shown to an MCP client.
      </p>
    </div>
  );
}
