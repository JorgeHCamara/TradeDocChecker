import type { Market, MarketId } from "../api";

// Flags as inline SVG: Windows shows flag emoji as plain letters ("BR", "CA").
export function Flag({ market }: { market: MarketId }) {
  if (market === "ca") {
    return (
      <svg className="flag" viewBox="0 0 9600 4800" aria-hidden="true">
        <path fill="#d52b1e" d="M0 0h2400l99 99h4602l99-99h2400v4800h-2400l-99-99h-4602l-99 99H0z" />
        <path
          fill="#fff"
          d="M2400 0h4800v4800h-4800zm2490 4430-45-863a95 95 0 0 1 111-98l859 151-116-320a65 65 0 0 1 20-73l941-762-212-99a65 65 0 0 1-34-79l186-572-542 115a65 65 0 0 1-73-38l-105-247-423 454a65 65 0 0 1-111-57l204-1052-327 189a65 65 0 0 1-91-27l-332-652-332 652a65 65 0 0 1-91 27l-327-189 204 1052a65 65 0 0 1-111 57l-423-454-105 247a65 65 0 0 1-73 38l-542-115 186 572a65 65 0 0 1-34 79l-212 99 941 762a65 65 0 0 1 20 73l-116 320 859-151a95 95 0 0 1 111 98l-45 863z"
        />
      </svg>
    );
  }
  return (
    <svg className="flag" viewBox="0 0 20 14" aria-hidden="true">
      <rect width="20" height="14" fill="#009c3b" />
      <path d="M10 1.4 18.6 7 10 12.6 1.4 7z" fill="#ffdf00" />
      <circle cx="10" cy="7" r="3.4" fill="#002776" />
      <path d="M6.75 6.1a7.6 7.6 0 0 1 6.85 2.35" stroke="#fff" strokeWidth="0.6" fill="none" />
    </svg>
  );
}

interface Props {
  markets: Market[];
  selected: MarketId;
  disabled: boolean;
  onSelect: (market: MarketId) => void;
}

export function MarketSwitch({ markets, selected, disabled, onSelect }: Props) {
  return (
    <div className="market-switch" role="radiogroup" aria-label="Market">
      {markets.map((m) => (
        <button
          key={m.id}
          role="radio"
          aria-checked={m.id === selected}
          className={m.id === selected ? "selected" : ""}
          disabled={disabled}
          onClick={() => onSelect(m.id)}
        >
          <Flag market={m.id} />
          <span>{m.name}</span>
        </button>
      ))}
    </div>
  );
}
