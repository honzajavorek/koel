// Pure filtering, sorting and URL state logic, kept free of DOM so it can be tested with node --test.
//
// A product is one shoe model with offers: colors from the shop and second-hand listings.
// Filters apply to offers. A product is shown when at least one of its offers matches them all,
// and it then carries just the matching offers.

export const GROUPS = [
  { key: "types", param: "typ", label: "Typ" },
  { key: "seasons", param: "sezona", label: "Sezóna" },
  { key: "materials", param: "material", label: "Materiál" },
  { key: "colors", param: "barva", label: "Barva" },
];

// "new" means new from a shop, the rest are second-hand conditions as Vinted names them
export const CONDITIONS = [
  { value: "new", label: "Nové z obchodu" },
  { value: "Nový s visačkou", label: "Nové s visačkou" },
  { value: "Nový bez visačky", label: "Nové bez visačky" },
  { value: "Velmi dobrý", label: "Velmi dobrý stav" },
  { value: "Dobrý", label: "Dobrý stav" },
  { value: "Uspokojivý", label: "Uspokojivý stav" },
  { value: "used", label: "Použité, stav neuveden" },
];

export function conditionOf(item) {
  if (!item.second_hand) return "new";
  return item.condition ?? "used";
}

export function emptyState() {
  return {
    size: null,
    types: new Set(),
    seasons: new Set(),
    materials: new Set(),
    colors: new Set(),
    condition: new Set(),
  };
}

/** Price of an offer in the given size, otherwise its lowest price. */
export function priceFor(item, size) {
  const variants = size ? item.variants.filter((v) => v.size === size) : item.variants;
  return Math.min(...(variants.length ? variants : item.variants).map((v) => v.price));
}

function matchesCondition(item, condition) {
  if (condition.size === 0) return true;
  return condition.has(conditionOf(item));
}

function matches(item, state, skipGroup = null) {
  if (state.size && !item.variants.some((v) => v.size === state.size)) return false;
  if (skipGroup !== "condition" && !matchesCondition(item, state.condition)) return false;
  return GROUPS.every(({ key }) => {
    const selected = state[key];
    return key === skipGroup || selected.size === 0 || item[key].some((value) => selected.has(value));
  });
}

export function filterProducts(products, state) {
  return products.flatMap((product) => {
    const offers = product.offers.filter((offer) => matches(offer, state));
    return offers.length ? [{ ...product, offers }] : [];
  });
}

/** Cheapest offer in the given size, or the cheapest offer at all when none comes in that size. */
export function productPrice(product, size) {
  const inSize = size ? product.offers.filter((offer) => offer.variants.some((v) => v.size === size)) : [];
  return Math.min(...(inSize.length ? inSize : product.offers).map((offer) => priceFor(offer, size)));
}

/** How many products each option would yield, given all the other active filters. */
export function facetCounts(products, state, group) {
  const counts = new Map();
  for (const product of products) {
    const values = new Set();
    for (const offer of product.offers) {
      if (!matches(offer, state, group)) continue;
      for (const value of group === "condition" ? [conditionOf(offer)] : offer[group]) values.add(value);
    }
    for (const value of values) counts.set(value, (counts.get(value) ?? 0) + 1);
  }
  return counts;
}

export function sizesOf(products) {
  const sizes = new Set(products.flatMap((product) => product.offers.flatMap((offer) => offer.variants.map((v) => v.size))));
  return [...sizes].sort((a, b) => Number(a) - Number(b));
}

export function stateToHash(state) {
  const params = new URLSearchParams();
  if (state.size) params.set("velikost", state.size);
  for (const { key, param } of GROUPS) {
    for (const value of state[key]) params.append(param, value);
  }
  for (const value of state.condition) params.append("stav", value);
  const query = params.toString();
  return query ? `#${query}` : "";
}

export function hashToState(hash) {
  const params = new URLSearchParams(hash.replace(/^#/, ""));
  const state = emptyState();
  state.size = params.get("velikost") || null;
  for (const { key, param } of GROUPS) state[key] = new Set(params.getAll(param));
  const conditions = CONDITIONS.map((c) => c.value);
  state.condition = new Set(params.getAll("stav").filter((v) => conditions.includes(v)));
  return state;
}

// --- Home page with type tiles ------------------------------------------------

/** The listing of all shoes needs a non-empty hash, an empty one means the home page. */
export const ALL_HASH = "#vse";

export function isHome(hash) {
  return hash.replace(/^#/, "") === "";
}

export function listingHash(state) {
  return stateToHash(state) || ALL_HASH;
}

/** One tile per type which has any shoes (in the given size), linking to the listing filtered to it. */
export function typeTiles(products, types, size) {
  const used = new Set();
  return types.flatMap((type) => {
    const state = { ...emptyState(), size, types: new Set([type]) };
    const matching = filterProducts(products, state);
    if (matching.length === 0) return [];
    // a shop product photo always wins over a second-hand one, repeats are avoided only within the same kind
    // the photo illustrates the type, so it does not need to be available in the chosen size
    const offers = filterProducts(products, { ...state, size: null }).flatMap((product) => product.offers);
    const withPhoto = offers.filter((offer) => offer.image);
    const shop = withPhoto.filter((item) => !item.second_hand);
    const candidates = shop.length ? shop : withPhoto;
    const photo = candidates.find((item) => !used.has(item.image)) ?? candidates[0];
    if (photo) used.add(photo.image);
    return [
      { type, count: matching.length, image: photo?.image ?? null, secondHandImage: Boolean(photo?.second_hand), hash: listingHash(state) },
    ];
  });
}

// --- Inner dimensions -----------------------------------------------------------

function range(values) {
  const min = Math.min(...values);
  const max = Math.max(...values);
  return min === max ? String(min) : `${min}–${max}`;
}

/**
 * Inner length and width in mm per size, as measured by the shop, for the chosen size or all sizes.
 * Several colors of one model may differ by a few mm, which shows as a range.
 */
export function innerDimensions(offers, size) {
  const bySize = new Map();
  for (const offer of offers) {
    if (offer.second_hand) continue;
    for (const v of offer.variants) {
      if (!v.length_mm || !v.width_mm || (size && v.size !== size)) continue;
      const entry = bySize.get(v.size) ?? { lengths: [], widths: [] };
      entry.lengths.push(v.length_mm);
      entry.widths.push(v.width_mm);
      bySize.set(v.size, entry);
    }
  }
  return [...bySize]
    .sort(([a], [b]) => Number(a) - Number(b))
    .map(([size, { lengths, widths }]) => ({ size, length: range(lengths), width: range(widths) }));
}

// --- Shop and second-hand sections ------------------------------------------------

function offersOfKind(product, secondHand) {
  return product.offers.filter((offer) => offer.second_hand === secondHand);
}

/** Cheapest offer from the shop (secondHand false) or second-hand (true), in the size if one is chosen. */
export function sectionPrice(product, size, secondHand) {
  return productPrice({ ...product, offers: offersOfKind(product, secondHand) }, size);
}

/** Second-hand conditions as Vinted names them, best first. Offers without a condition go last. */
export const CONDITION_ORDER = ["Nový s visačkou", "Nový bez visačky", "Velmi dobrý", "Dobrý", "Uspokojivý"];

/** Sort key of a second-hand offer: its condition, best first, then its price. */
export function usedRank(offer, size) {
  const index = CONDITION_ORDER.indexOf(offer.condition);
  return [index === -1 ? CONDITION_ORDER.length : index, priceFor(offer, size)];
}

const compareKeys = (a, b) => a[0] - b[0] || a[1] - b[1];

function inSizeIfAny(offers, size) {
  const inSize = size ? offers.filter((offer) => offer.variants.some((v) => v.size === size)) : [];
  return inSize.length ? inSize : offers;
}

/**
 * Listing is split into new shoes from the shop first, cheapest first, and second-hand ones after,
 * from the best condition to the worst and cheapest first within a condition. A model offered both ways
 * shows in both. Products keep all their offers for the detail.
 */
export function splitSections(products, state) {
  const ranked = (secondHand, key) =>
    products
      .filter((product) => offersOfKind(product, secondHand).length > 0)
      .map((product) => [inSizeIfAny(offersOfKind(product, secondHand), state.size).map(key).sort(compareKeys)[0], product])
      .sort((a, b) => compareKeys(a[0], b[0]) || a[1].id.localeCompare(b[1].id))
      .map(([, product]) => product);
  return {
    shop: ranked(false, (offer) => [0, priceFor(offer, state.size)]),
    used: ranked(true, (offer) => usedRank(offer, state.size)),
  };
}

/** Listing state from the URL, with the size remembered from earlier visits when the URL has none. */
export function listingState(hash, rememberedSize) {
  const state = hashToState(hash);
  if (!state.size && rememberedSize) state.size = rememberedSize;
  return state;
}
