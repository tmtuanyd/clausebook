"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { type ComponentProps, type ReactNode, useState } from "react";

import { api, unwrap } from "@/api/client";
import { clausesQuery, contractsQuery, highlightsQuery } from "@/api/queries";
import type { ClauseSummary, Contract } from "@/api/types";
import { buttonClass, IconButton } from "@/components/button";
import { TrashIcon } from "@/components/icons";
import { Notice } from "@/components/notice";
import type { Mark, ReaderTarget } from "@/features/reader/marks";
import { Workspace } from "@/features/reader/workspace";
import { changeAddress } from "@/lib/address";
import { clauseLabel, preparedContracts } from "@/lib/contracts";
import { formatDateTime, plural } from "@/lib/format";
import { keepInView } from "@/lib/keep-in-view";

import { Upload, UploadField } from "./upload";

const doNothing = () => undefined;

/** The prepared contracts, for the HTML that is built in advance. */
export function PreparedContracts() {
  return (
    <Workspace
      target={null}
      marks={[]}
      activeId={null}
      onSelect={doNothing}
      pinned={null}
      isSheetOpen={false}
      onCloseSheet={doNothing}
    >
      <Column>
        <UploadField isReading={false} />
        <Prepared contracts={preparedContracts} openId={null} onOpen={doNothing} />
      </Column>
    </Workspace>
  );
}

export function ContractsPage() {
  const params = useSearchParams();
  const client = useQueryClient();
  const contracts = useQuery(contractsQuery).data ?? preparedContracts;
  const chosen = contracts.find(({ id }) => id === params.get("open"));
  // The document pane is never empty, but the list opens only a contract that was chosen.
  const open = chosen ?? contracts[0];
  const clauses = useQuery({ ...clausesQuery(open?.id ?? ""), enabled: chosen !== undefined });
  const clause = clauses.data?.find(({ id }) => id === params.get("clause"));
  const boxes = useQuery({
    ...highlightsQuery(open?.id ?? "", clause?.start ?? 0, clause?.end ?? 0),
    enabled: clause !== undefined,
  });
  const [isSheetOpen, setSheetOpen] = useState(false);

  const openContract = (id: string) => {
    changeAddress({ open: id, clause: null }, "replace");
  };
  const openClause = (id: string | null) => {
    changeAddress({ open: open?.id ?? null, clause: id }, "replace");
    setSheetOpen(true);
  };
  const remove = useMutation({
    mutationFn: (id: string) =>
      unwrap(api.DELETE("/api/contracts/{contract_id}", { params: { path: { contract_id: id } } })),
    onSuccess: () => {
      changeAddress({ open: null, clause: null }, "replace");
      void client.invalidateQueries({ queryKey: ["review"] });
      return client.invalidateQueries({ queryKey: contractsQuery.queryKey });
    },
  });

  const target: ReaderTarget | null = open
    ? {
        contractId: open.id,
        title: open.title,
        clause: clause?.heading ?? null,
        page: clause?.page ?? 1,
        key: `${open.id} ${clause?.id}`,
      }
    : null;
  const marks: Mark[] = clause
    ? [{ id: clause.id, label: "§", description: clause.heading, highlights: boxes.data ?? [] }]
    : [];

  const uploads = contracts.filter((contract) => contract.expires_at);
  const prepared = contracts.filter((contract) => !contract.expires_at);
  const shared = {
    openId: chosen?.id ?? null,
    onOpen: openContract,
    outline: chosen && (
      <Outline
        contract={chosen}
        clauses={clauses.data}
        error={clauses.error}
        activeId={clause?.id ?? null}
        onOpen={openClause}
      />
    ),
  };

  return (
    <Workspace
      target={target}
      marks={marks}
      activeId={clause?.id ?? null}
      onSelect={openClause}
      pinned={
        <p className="font-serif text-base">{clause ? clauseLabel(clause.heading) : open?.title}</p>
      }
      isSheetOpen={isSheetOpen}
      onCloseSheet={() => setSheetOpen(false)}
    >
      <Column>
        <Upload onAdded={(contract) => openContract(contract.id)} />
        {remove.error && <Notice tone="problem" title={remove.error.message} />}
        {uploads.length > 0 && (
          <section className="mt-8">
            <h2 className="mb-2 text-sm font-semibold">Yours</h2>
            <ContractList
              contracts={uploads}
              {...shared}
              onRemove={(id) => remove.mutate(id)}
              removing={remove.isPending ? remove.variables : null}
            />
          </section>
        )}
        <Prepared contracts={prepared} {...shared} />
      </Column>
    </Workspace>
  );
}

function Column({ children }: { children: ReactNode }) {
  return (
    <div className="mx-auto max-w-[44rem] px-5 pt-6 pb-16 lg:px-10 lg:pt-8">
      <h1 className="font-serif text-xl font-semibold tracking-[-0.012em] lg:text-2xl">
        The contracts
      </h1>
      <p className="mt-2 mb-6 max-w-[58ch] text-sm text-ink-soft">
        Twenty real agreements that companies filed with the US securities regulator, collected in
        the CUAD dataset by The Atticus Project. Parts marked [***] were blacked out before filing.
      </p>
      {children}
    </div>
  );
}

function Prepared(props: ComponentProps<typeof ContractList>) {
  return (
    <section className="mt-8">
      <h2 className="mb-2 text-sm font-semibold">Prepared collection</h2>
      <ContractList {...props} />
    </section>
  );
}

function ContractList({
  contracts,
  openId,
  onOpen,
  outline,
  onRemove,
  removing,
}: {
  contracts: Contract[];
  openId: string | null;
  onOpen: (id: string) => void;
  outline?: ReactNode;
  onRemove?: (id: string) => void;
  removing?: string | null;
}) {
  return (
    <ul className="border-t border-rule">
      {contracts.map((contract) => {
        const isOpen = contract.id === openId;
        return (
          <li key={contract.id} className="border-b border-rule">
            {/* Opening one contract closes another, which can move this one out of view. */}
            <div ref={isOpen ? keepInView : undefined} className="flex items-start gap-2">
              <button
                type="button"
                aria-expanded={isOpen}
                onClick={() => onOpen(contract.id)}
                className="group min-w-0 flex-1 py-3 text-left"
              >
                <span
                  className={`block font-serif text-base group-hover:text-pen ${isOpen ? "font-semibold" : ""}`}
                >
                  {contract.title}
                </span>
                <span className="block text-xs text-ink-soft">
                  {contract.kind}, {plural(contract.page_count, "page")},{" "}
                  {plural(contract.clause_count, "passage")}
                  {contract.expires_at && `, deleted on ${formatDateTime(contract.expires_at)}`}
                </span>
              </button>
              {onRemove && (
                <IconButton
                  label={`Delete ${contract.title}`}
                  disabled={removing === contract.id}
                  onClick={() => onRemove(contract.id)}
                  className="mt-2"
                >
                  <TrashIcon />
                </IconButton>
              )}
            </div>
            {isOpen && outline}
          </li>
        );
      })}
    </ul>
  );
}

/** The clauses that the splitter found, each opening its place in the document. */
function Outline({
  contract,
  clauses,
  error,
  activeId,
  onOpen,
}: {
  contract: Contract;
  clauses: ClauseSummary[] | undefined;
  error: Error | null;
  activeId: string | null;
  onOpen: (id: string | null) => void;
}) {
  return (
    <div className="pb-5">
      {/* Once the clauses are there, enough of them is scrolled into view. */}
      <div
        ref={clauses ? keepInView : undefined}
        className="mb-2 -ml-4 flex scroll-mb-[45vh] flex-wrap"
      >
        <Link href={{ pathname: "/", query: { in: contract.id } }} className={buttonClass("quiet")}>
          Ask about this contract
        </Link>
        <button
          type="button"
          onClick={() => onOpen(null)}
          className={buttonClass("quiet", "lg:hidden")}
        >
          Open the document
        </button>
      </div>
      {error && (
        <p className="text-sm text-ink-soft">The clauses cannot be listed. {error.message}</p>
      )}
      <ol className="text-sm">
        {clauses?.map((clause, index) => {
          const isActive = clause.id === activeId;
          const [section = "", ...rest] = clause.heading.split(" / ");
          // The section is named once, on its first line.
          const isInside =
            rest.length > 0 && clauses[index - 1]?.heading.split(" / ")[0] === section;
          const label = clauseLabel(isInside ? rest.join(" / ") : clause.heading);
          return (
            <li key={clause.id}>
              <button
                type="button"
                aria-pressed={isActive}
                onClick={() => onOpen(clause.id)}
                className={`flex w-full items-baseline gap-4 rounded-sm px-2 py-1.5 text-left transition-colors ${
                  isActive ? "" : "text-ink-soft hover:bg-raised hover:text-ink"
                }`}
              >
                <span className={`min-w-0 flex-1 ${isInside ? "pl-5" : ""}`}>
                  <span className={isActive ? "marked" : ""}>{label || "Opening text"}</span>
                </span>
                <span
                  data-thread-start={isActive ? "" : undefined}
                  className="pr-2 text-xs tabular-nums"
                >
                  {clause.page}
                </span>
              </button>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
