import assert from "node:assert/strict";
import { test } from "node:test";

import {
  conditionOf,
  emptyState,
  facetCounts,
  filterProducts,
  hashToState,
  innerDimensions,
  isHome,
  listingState,
  listingHash,
  typeTiles,
  priceFor,
  sizesOf,
  productPrice,
  sectionPrice,
  splitSections,
  usedRank,
  stateToHash,
} from "./filters.js";

const items = [
  {
    id: "bosonozka:1",
    second_hand: false,
    variants: [
      { size: "24", price: 2011, length_mm: 162, width_mm: 66 },
      { size: "29", price: 2117 },
    ],
    types: ["Zimní boty", "Kotníkové boty"],
    seasons: ["Zima"],
    materials: ["Semiš", "Vlna"],
    colors: ["Modrá"],
  },
  {
    id: "vinted:2",
    second_hand: true,
    condition: "Dobrý",
    variants: [{ size: "24", price: 450 }],
    types: ["Tenisky"],
    seasons: [],
    materials: [],
    colors: ["Růžová", "Bílá"],
  },
  {
    id: "vinted:3",
    second_hand: true,
    variants: [{ size: "23.5", price: 900 }],
    types: ["Zimní boty"],
    seasons: ["Zima"],
    materials: ["Kůže"],
    colors: ["Modrá"],
  },
];

// every offer on its own, as unpaired second-hand offers are
const products = (offers) => offers.map((offer) => ({ id: offer.id, name: null, offers: [offer] }));
const singles = products(items);

const state = (overrides) => ({ ...emptyState(), ...overrides });
const ids = (list) => list.map((i) => i.id);

test("no filters return everything", () => {
  assert.deepEqual(ids(filterProducts(singles, emptyState())), ["bosonozka:1", "vinted:2", "vinted:3"]);
});

test("size filter keeps items available in that size", () => {
  assert.deepEqual(ids(filterProducts(singles, state({ size: "24" }))), ["bosonozka:1", "vinted:2"]);
  assert.deepEqual(ids(filterProducts(singles, state({ size: "29" }))), ["bosonozka:1"]);
});

test("options within a group are OR, groups are AND", () => {
  const s = state({ types: new Set(["Tenisky", "Zimní boty"]), colors: new Set(["Modrá"]) });
  assert.deepEqual(ids(filterProducts(singles, s)), ["bosonozka:1", "vinted:3"]);
});

test("condition filter distinguishes shop items and second-hand conditions", () => {
  assert.deepEqual(ids(filterProducts(singles, state({ condition: new Set(["new"]) }))), ["bosonozka:1"]);
  assert.deepEqual(ids(filterProducts(singles, state({ condition: new Set(["Dobrý"]) }))), ["vinted:2"]);
  assert.deepEqual(ids(filterProducts(singles, state({ condition: new Set(["new", "Dobrý"]) }))), ["bosonozka:1", "vinted:2"]);
});

test("second-hand item without a known condition", () => {
  assert.equal(conditionOf(items[2]), "used");
  assert.equal(conditionOf(items[0]), "new");
  assert.equal(conditionOf(items[1]), "Dobrý");
});

test("condition facet counts", () => {
  assert.deepEqual(facetCounts(singles, emptyState(), "condition"), new Map([["new", 1], ["Dobrý", 1], ["used", 1]]));
});

test("price is for the selected size, otherwise the lowest", () => {
  assert.equal(priceFor(items[0], null), 2011);
  assert.equal(priceFor(items[0], "29"), 2117);
});

test("facet counts ignore the group's own selection but respect others", () => {
  const s = state({ types: new Set(["Tenisky"]), colors: new Set(["Modrá"]) });
  assert.deepEqual(facetCounts(singles, s, "types"), new Map([["Zimní boty", 2], ["Kotníkové boty", 1]]));
  assert.deepEqual(facetCounts(singles, s, "colors"), new Map([["Růžová", 1], ["Bílá", 1]]));
});

test("sizes are sorted numerically", () => {
  assert.deepEqual(sizesOf(singles), ["23.5", "24", "29"]);
});

test("state round-trips through the URL hash", () => {
  const s = state({ size: "24", types: new Set(["Zimní boty", "Tenisky"]), condition: new Set(["Velmi dobrý"]) });
  const hash = stateToHash(s);
  assert.deepEqual(hashToState(hash), s);
});

test("empty state has an empty hash and unknown hash values are ignored", () => {
  assert.equal(stateToHash(emptyState()), "");
  assert.deepEqual(hashToState("#foo=bar&razeni=price-desc"), emptyState());
});

test("empty hash is the home page, anything else is the listing", () => {
  assert.equal(isHome(""), true);
  assert.equal(isHome("#"), true);
  assert.equal(isHome("#typ=Tenisky"), false);
  assert.equal(isHome("#vse"), false);
});

test("listing without any filters still has a hash so it does not fall back to home", () => {
  assert.equal(listingHash(emptyState()), "#vse");
  assert.equal(listingHash(state({ types: new Set(["Tenisky"]) })), "#typ=Tenisky");
  assert.deepEqual(hashToState("#vse"), emptyState());
});

test("type tiles count items per type, skip empty types and link to a pre-filtered listing", () => {
  const tiles = typeTiles(singles, ["Tenisky", "Sandály", "Zimní boty"], null);
  assert.deepEqual(
    tiles.map(({ type, count, hash }) => [type, count, hash]),
    [
      ["Tenisky", 1, "#typ=Tenisky"],
      ["Zimní boty", 2, "#typ=Zimn%C3%AD+boty"],
    ],
  );
});

test("type tiles respect the chosen size and carry it to the listing", () => {
  const tiles = typeTiles(singles, ["Tenisky", "Zimní boty"], "23.5");
  assert.deepEqual(
    tiles.map(({ type, count, hash }) => [type, count, hash]),
    [["Zimní boty", 1, "#velikost=23.5&typ=Zimn%C3%AD+boty"]],
  );
});

test("type tile photo prefers a product photo from a shop over second-hand photos", () => {
  const withImages = items.map((item) => ({ ...item, image: `https://img/${item.id}` }));
  const [winter] = typeTiles(products(withImages), ["Zimní boty"], null);
  assert.equal(winter.image, "https://img/bosonozka:1");
  const [sneakers] = typeTiles(products(withImages), ["Tenisky"], null);
  assert.equal(sneakers.image, "https://img/vinted:2");
});

test("type tile photo comes from the shop even if a previous tile already shows it", () => {
  const withImages = items.map((item) => ({ ...item, image: `https://img/${item.id}` }));
  const tiles = typeTiles(products(withImages), ["Kotníkové boty", "Zimní boty"], null);
  assert.deepEqual(
    tiles.map((t) => [t.image, t.secondHandImage]),
    [
      ["https://img/bosonozka:1", false],
      ["https://img/bosonozka:1", false],
    ],
  );
});

test("type tiles prefer a shop photo not used by a previous tile", () => {
  const shop2 = { ...items[0], id: "bosonozka:2", types: ["Zimní boty"], image: "https://img/bosonozka:2" };
  const withImages = [...items.map((item) => ({ ...item, image: `https://img/${item.id}` })), shop2];
  const tiles = typeTiles(products(withImages), ["Kotníkové boty", "Zimní boty"], null);
  assert.deepEqual(
    tiles.map((t) => t.image),
    ["https://img/bosonozka:1", "https://img/bosonozka:2"],
  );
});

test("type tiles fall back to a second-hand photo only when the shop has none, still avoiding repeats", () => {
  const usedOnly = [
    { ...items[1], id: "vinted:a", types: ["Tenisky", "Plátěnky"], image: "https://img/a" },
    { ...items[1], id: "vinted:b", types: ["Plátěnky"], image: "https://img/b" },
  ];
  const tiles = typeTiles(products(usedOnly), ["Tenisky", "Plátěnky"], null);
  assert.deepEqual(
    tiles.map((t) => [t.image, t.secondHandImage]),
    [
      ["https://img/a", true],
      ["https://img/b", true],
    ],
  );
});

test("type tile photo comes from the shop even when the chosen size is only available second-hand", () => {
  const withImages = items.map((item) => ({ ...item, image: `https://img/${item.id}` }));
  const [winter] = typeTiles(products(withImages), ["Zimní boty"], "23.5");
  assert.deepEqual([winter.count, winter.image, winter.secondHandImage], [1, "https://img/bosonozka:1", false]);
});


// --- products grouping several offers of one model ---------------------------

const dimo = {
  id: "model:dimo",
  name: "Dimo",
  offers: [
    { ...items[0], id: "bosonozka:5", colors: ["Červená"] },
    { ...items[1], id: "vinted:6", types: ["Kotníkové boty"], colors: ["Modrá"] },
    { ...items[2], id: "vinted:7", types: ["Kotníkové boty"], colors: ["Modrá"] },
  ],
};

test("a product matches when any of its offers does, and keeps only the matching offers", () => {
  const [match] = filterProducts([dimo], state({ colors: new Set(["Modrá"]) }));
  assert.equal(match.id, "model:dimo");
  assert.deepEqual(ids(match.offers), ["vinted:6", "vinted:7"]);
  assert.deepEqual(filterProducts([dimo], state({ colors: new Set(["Zelená"]) })), []);
});

test("one offer has to match all the filters, not a mix of offers", () => {
  // the red one is new, the blue ones second-hand, so there is no new blue one
  const s = state({ colors: new Set(["Modrá"]), condition: new Set(["new"]) });
  assert.deepEqual(filterProducts([dimo], s), []);
});

test("product price is its cheapest offer in the chosen size", () => {
  assert.equal(productPrice(dimo, null), 450);
  assert.equal(productPrice(dimo, "29"), 2117);
});

test("facet counts count a product once even if several of its offers have the value", () => {
  assert.equal(facetCounts([dimo], emptyState(), "colors").get("Modrá"), 1);
  assert.equal(facetCounts([dimo], emptyState(), "condition").get("Dobrý"), 1);
});

test("sizes include all offers of a product", () => {
  assert.deepEqual(sizesOf([dimo]), ["23.5", "24", "29"]);
});

test("type tiles count products, not offers", () => {
  const [ankle] = typeTiles([dimo], ["Kotníkové boty"], null);
  assert.equal(ankle.count, 1);
});


// --- inner dimensions --------------------------------------------------------

const shopOffer = (id, variants) => ({ id, second_hand: false, variants });

test("inner dimensions list each size of shop offers, sorted by size", () => {
  const offer = shopOffer("bosonozka:9", [
    { size: "29", price: 2117, length_mm: 191, width_mm: 74 },
    { size: "24", price: 2011, length_mm: 162, width_mm: 66 },
    { size: "25", price: 2011 },
  ]);
  assert.deepEqual(innerDimensions([offer], null), [
    { size: "24", length: "162", width: "66" },
    { size: "29", length: "191", width: "74" },
  ]);
});

test("inner dimensions only for the chosen size", () => {
  assert.deepEqual(innerDimensions([items[0]], "24"), [{ size: "24", length: "162", width: "66" }]);
  assert.deepEqual(innerDimensions([items[0]], "29"), []);
});

test("inner dimensions of several colors of a model show a range when they differ", () => {
  const offers = [
    shopOffer("bosonozka:1", [{ size: "24", price: 1, length_mm: 162, width_mm: 66 }]),
    shopOffer("bosonozka:2", [{ size: "24", price: 1, length_mm: 160, width_mm: 66 }]),
  ];
  assert.deepEqual(innerDimensions(offers, null), [{ size: "24", length: "160–162", width: "66" }]);
});

test("second-hand offers have no measured inner dimensions", () => {
  assert.deepEqual(innerDimensions([items[1], items[2]], null), []);
});


// --- shop and second-hand sections ---------------------------------------------

test("a product with shop and second-hand offers is in both sections, others in one", () => {
  const { shop, used } = splitSections([dimo, ...singles], emptyState());
  assert.deepEqual(ids(shop), ["bosonozka:1", "model:dimo"]); // both 2011 Kč, ties by id
  assert.deepEqual(ids(used), ["model:dimo", "vinted:2", "vinted:3"]);
});

test("section price is the cheapest offer of that kind", () => {
  assert.equal(sectionPrice(dimo, null, false), 2011);
  assert.equal(sectionPrice(dimo, null, true), 450);
  assert.equal(sectionPrice(dimo, "23.5", true), 900);
});

test("shop section is sorted from the cheapest", () => {
  const cheapShop = { id: "model:x", name: "X", offers: [{ ...items[0], id: "bosonozka:8", variants: [{ size: "24", price: 1500 }] }, { ...items[1], id: "vinted:9", variants: [{ size: "24", price: 990 }] }] };
  const { shop } = splitSections([dimo, cheapShop], emptyState());
  assert.deepEqual(ids(shop), ["model:x", "model:dimo"]); // 1500 before 2011
});

const used = (id, price, condition) => ({ id, second_hand: true, condition, variants: [{ size: "30", price }], types: [], seasons: [], materials: [], colors: [] });

test("second-hand rank is the condition, best first, then the price", () => {
  assert.deepEqual(usedRank(used("v:1", 450, "Nový s visačkou"), null), [0, 450]);
  assert.deepEqual(usedRank(used("v:2", 450, "Uspokojivý"), null), [4, 450]);
  assert.deepEqual(usedRank(used("v:3", 99, undefined), null), [5, 99]); // unknown condition last
});

test("second-hand section goes from the best condition to the worst, cheapest first within a condition", () => {
  const products = [
    used("v:worn", 50, "Uspokojivý"), used("v:good2", 300, "Dobrý"), used("v:new", 700, "Nový s visačkou"),
    used("v:good1", 120, "Dobrý"), used("v:vgood", 900, "Velmi dobrý"), used("v:unknown", 40, undefined),
  ].map((offer) => ({ id: offer.id, name: null, offers: [offer] }));
  const { used: section } = splitSections(products, emptyState());
  assert.deepEqual(ids(section), ["v:new", "v:vgood", "v:good1", "v:good2", "v:worn", "v:unknown"]);
});

test("a model in the second-hand section ranks by its best second-hand offer", () => {
  const model = { id: "model:y", name: "Y", offers: [{ ...items[0], id: "bosonozka:7" }, used("v:a", 400, "Uspokojivý"), used("v:b", 650, "Velmi dobrý")] };
  const other = { id: "v:c", name: null, offers: [used("v:c", 600, "Velmi dobrý")] };
  const { used: section } = splitSections([other, model], emptyState());
  assert.deepEqual(ids(section), ["v:c", "model:y"]); // both very good: 600 before 650
});


// --- remembered size ---------------------------------------------------------------

test("listing without a size in the URL uses the remembered size", () => {
  assert.deepEqual(listingState("#typ=Tenisky", "26"), state({ size: "26", types: new Set(["Tenisky"]) }));
  assert.deepEqual(listingState("#vse", "26"), state({ size: "26" }));
});

test("a size in the URL wins over the remembered one, and no remembered size means all sizes", () => {
  assert.deepEqual(listingState("#velikost=30&typ=Tenisky", "26"), state({ size: "30", types: new Set(["Tenisky"]) }));
  assert.deepEqual(listingState("#typ=Tenisky", null), state({ types: new Set(["Tenisky"]) }));
});
