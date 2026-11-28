import {
  CONDITIONS,
  GROUPS,
  emptyState,
  facetCounts,
  filterProducts,
  innerDimensions,
  isHome,
  listingState,
  listingHash,
  priceFor,
  sizesOf,
  sectionPrice,
  splitSections,
  usedRank,
  typeTiles,
} from "./filters.js";

const PAGE_SIZE = 48;
const SIZE_STORAGE_KEY = "koel:size";
const SOURCE_NAMES = { bosonozka: "Bosonožka", vinted: "Vinted" };
const SWATCHES = {
  Černá: "#1d1d1d",
  Bílá: "#ffffff",
  Šedá: "#9a9a9a",
  Hnědá: "#7a4b2a",
  Béžová: "#d8c3a0",
  Modrá: "#2f63c0",
  Zelená: "#4e8a3e",
  Červená: "#cc2b2b",
  Vínová: "#7a1f3a",
  Růžová: "#ef8fb4",
  Fialová: "#8a5cc2",
  Žlutá: "#f1c832",
  Oranžová: "#ee8a2a",
  Zlatá: "linear-gradient(135deg, #f7e08a, #b8892d)",
  Stříbrná: "linear-gradient(135deg, #f2f2f2, #9da3a8)",
  Barevná: "conic-gradient(#e44, #fc3, #4c4, #39f, #a5e, #e44)",
};

const data = JSON.parse(document.getElementById("data").textContent);
const products = data.products;
const priceFormat = new Intl.NumberFormat("cs-CZ", { style: "currency", currency: "CZK", maximumFractionDigits: 0 });

const $ = (id) => document.getElementById(id);
const el = {
  size: $("size"),
  openFilters: $("open-filters"),
  filterCount: $("filter-count"),
  dialog: $("filters"),
  groups: $("filter-groups"),
  clear: $("clear-filters"),
  showResults: $("show-results"),
  summary: $("summary"),
  active: $("active-filters"),
  results: $("results"),
  sections: {
    shop: { section: $("section-shop"), list: document.querySelector("#section-shop .results"), count: document.querySelector("#section-shop .section-count") },
    used: { section: $("section-used"), list: document.querySelector("#section-used .results"), count: document.querySelector("#section-used .section-count") },
  },
  more: $("more"),
  notices: $("notices"),
  updated: $("updated"),
  template: $("card-template"),
  productDialog: $("product"),
  productHeading: $("product-heading"),
  productSummary: $("product-summary"),
  offers: $("offers"),
  offerTemplate: $("offer-template"),
  viewer: $("viewer"),
  viewerSlides: $("viewer-slides"),
  viewerCounter: $("viewer-counter"),
  viewerClose: $("viewer-close"),
  viewerPrev: $("viewer-prev"),
  viewerNext: $("viewer-next"),
  slideTemplate: $("slide-template"),
  home: $("home"),
  listing: $("listing"),
  homeHeading: $("home-heading"),
  homeSize: $("home-size"),
  tiles: $("type-tiles"),
  tileTemplate: $("tile-template"),
  allLink: $("all-link"),
  listingHeading: $("listing-heading"),
  homeLink: $("home-link"),
  backLink: $("back-link"),
  skipLink: $("skip-link"),
};
const TITLE = document.title;

let state = emptyState();
let visible = []; // all products matching the filters
// The shop section is short and shown whole; the long second-hand section is shown PAGE_SIZE at a time,
// with its "show more" button at its end, so new cards always appear right where the button was.
let usedQueue = [];
let rendered = 0;

function storedSize() {
  return localStorage.getItem(SIZE_STORAGE_KEY) || null;
}

function rememberSize(size) {
  if (size) localStorage.setItem(SIZE_STORAGE_KEY, size);
  else localStorage.removeItem(SIZE_STORAGE_KEY);
}

function plural(n, one, few, many) {
  if (n === 1) return one;
  if (n >= 2 && n <= 4) return few;
  return many;
}

// a result is either a model with several offers or a single offer, so it is not a "pair of shoes"
function countLabel(n) {
  return `${n.toLocaleString("cs-CZ")} ${plural(n, "výsledek", "výsledky", "výsledků")}`;
}

function activeFilterCount() {
  return GROUPS.reduce((sum, { key }) => sum + state[key].size, 0) + state.condition.size;
}

function setState(change, { scroll = false } = {}) {
  state = { ...state, ...change };
  rememberSize(state.size);
  history.replaceState(null, "", listingHash(state));
  update();
  if (scroll) el.results.scrollIntoView({ block: "start" });
}

function toggle(group, value, checked) {
  const next = new Set(state[group]);
  if (checked) next.add(value);
  else next.delete(value);
  setState({ [group]: next });
}

// --- Static controls ---------------------------------------------------------

function goHome(event) {
  event.preventDefault();
  history.pushState(null, "", location.pathname + location.search);
  route({ focus: true });
}

function setupControls() {
  for (const size of sizesOf(products)) {
    el.size.add(new Option(size.replace(".", ","), size));
    el.homeSize.add(new Option(size.replace(".", ","), size));
  }

  el.size.addEventListener("change", () => setState({ size: el.size.value || null }));
  el.openFilters.addEventListener("click", () => el.dialog.showModal());
  el.clear.addEventListener("click", () => {
    const empty = emptyState();
    setState({ ...Object.fromEntries(GROUPS.map(({ key }) => [key, empty[key]])), condition: empty.condition });
  });
  el.dialog.addEventListener("click", (event) => {
    if (event.target === el.dialog) el.dialog.close(); // click on the backdrop
  });
  el.dialog.addEventListener("close", () => el.openFilters.focus());
  el.productDialog.addEventListener("click", (event) => {
    if (event.target === el.productDialog) el.productDialog.close(); // click on the backdrop
  });
  el.productDialog.addEventListener("close", () => {
    if (productOpener?.isConnected) productOpener.focus();
    productOpener = null;
  });
  el.more.addEventListener("click", () => renderMore({ focus: true }));
  new IntersectionObserver((entries) => {
    if (entries.some((e) => e.isIntersecting) && rendered < usedQueue.length) renderMore();
  }, { rootMargin: "600px" }).observe(el.more);
  el.homeSize.addEventListener("change", () => {
    rememberSize(el.homeSize.value || null);
    renderHome();
  });
  el.homeLink.addEventListener("click", goHome);
  el.backLink.addEventListener("click", goHome);
  // a plain #results link would change the hash, which is where the app keeps its state
  el.skipLink.addEventListener("click", (event) => {
    event.preventDefault();
    (isHome(location.hash) ? el.homeHeading : el.results).focus();
  });
  window.addEventListener("hashchange", () => route({ focus: true }));

  const date = new Date(data.generated_at);
  el.updated.textContent = `Aktualizováno ${date.toLocaleString("cs-CZ", { dateStyle: "long", timeStyle: "short" })}.`;

  const failed = Object.entries(data.sources).filter(([, s]) => !s.ok);
  for (const [name] of failed) {
    const notice = document.createElement("p");
    notice.className = "notice";
    notice.textContent = `Data z ${SOURCE_NAMES[name] ?? name} se při poslední aktualizaci nepodařilo načíst, nabídka je proto neúplná.`;
    el.notices.append(notice);
  }
}

// --- Home page -------------------------------------------------------------------

function renderTile({ type, count, image, secondHandImage, hash }) {
  const node = el.tileTemplate.content.firstElementChild.cloneNode(true);
  const link = node.querySelector(".tile-link");
  link.href = hash;
  const img = node.querySelector("img");
  if (image) img.src = image;
  else img.remove();
  if (secondHandImage) node.querySelector(".tile-photo").classList.add("tile-photo-used");
  node.querySelector(".tile-name").textContent = type;
  node.querySelector(".tile-count").textContent = countLabel(count);
  return node;
}

function renderHome() {
  const size = storedSize();
  el.homeSize.value = size ?? "";
  if (el.homeSize.value !== (size ?? "")) el.homeSize.value = "";
  el.tiles.replaceChildren(...typeTiles(products, data.vocabulary.types, size).map(renderTile));
  const all = filterProducts(products, { ...emptyState(), size });
  el.allLink.href = listingHash({ ...emptyState(), size });
  el.allLink.textContent = `Všechny boty (${all.length.toLocaleString("cs-CZ")})`;
}

// --- Filters dialog ------------------------------------------------------------

function optionChip(group, value, label, count, checked) {
  const chip = document.createElement("label");
  chip.className = "chip";
  const input = document.createElement("input");
  input.type = "checkbox";
  input.value = value;
  input.checked = checked;
  input.disabled = !checked && count === 0;
  input.addEventListener("change", () => toggle(group, value, input.checked));
  chip.append(input);
  if (group === "colors") {
    const swatch = document.createElement("span");
    swatch.className = "swatch";
    swatch.style.background = SWATCHES[value] ?? "transparent";
    swatch.setAttribute("aria-hidden", "true");
    chip.append(swatch);
  }
  const text = document.createElement("span");
  text.textContent = label;
  const number = document.createElement("span");
  number.className = "chip-count";
  number.textContent = count.toLocaleString("cs-CZ");
  chip.append(text, number);
  return chip;
}

function renderGroup(title, group, options) {
  const fieldset = document.createElement("fieldset");
  fieldset.className = "filter-group";
  const legend = document.createElement("legend");
  legend.textContent = title;
  const list = document.createElement("div");
  list.className = "chips";
  const counts = facetCounts(products, state, group);
  for (const { value, label } of options) {
    const checked = state[group].has(value);
    const count = counts.get(value) ?? 0;
    if (count === 0 && !checked) continue;
    list.append(optionChip(group, value, label, count, checked));
  }
  fieldset.append(legend, list);
  return fieldset;
}

function renderFilters() {
  const focusedValue = document.activeElement?.closest?.(".filter-group") ? document.activeElement.value : null;
  const focusedGroup = document.activeElement?.closest?.(".filter-group")?.dataset.group;
  const groups = [renderGroup("Stav", "condition", CONDITIONS)];
  groups[0].dataset.group = "condition";
  for (const { key, label } of GROUPS) {
    const options = data.vocabulary[key].map((value) => ({ value, label: value }));
    const fieldset = renderGroup(label, key, options);
    fieldset.dataset.group = key;
    groups.push(fieldset);
  }
  el.groups.replaceChildren(...groups);
  if (focusedGroup) {
    // keep keyboard focus on the checkbox that was just toggled
    el.groups.querySelector(`[data-group="${focusedGroup}"] input[value="${CSS.escape(focusedValue)}"]`)?.focus();
  }
}

function renderActiveFilters() {
  const chips = [];
  const add = (label, remove) => {
    const li = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "active-chip";
    button.setAttribute("aria-label", `Zrušit filtr ${label}`);
    button.innerHTML = `<span></span><span aria-hidden="true">✕</span>`;
    button.firstChild.textContent = label;
    button.addEventListener("click", remove);
    li.append(button);
    chips.push(li);
  };
  for (const { value, label } of CONDITIONS) {
    if (state.condition.has(value)) add(label, () => toggle("condition", value, false));
  }
  for (const { key } of GROUPS) {
    for (const value of state[key]) add(value, () => toggle(key, value, false));
  }
  el.active.replaceChildren(...chips);
}

// --- Results -------------------------------------------------------------------

const formatSize = (size) => size.replace(".", ",");
const formatPrice = (price) => priceFormat.format(price);

function sizesText(offer) {
  const sizes = offer.variants.map((v) => formatSize(v.size));
  return offer.second_hand ? `Velikost ${sizes[0]}` : `Skladem: ${sizes.join(", ")}`;
}

function sizeRangeText(offers) {
  const sizes = sizesOf([{ offers }]);
  if (sizes.length === 1) return `Velikost ${formatSize(sizes[0])}`;
  return `Velikosti ${formatSize(sizes[0])}–${formatSize(sizes.at(-1))}`;
}

// Everything here is barefoot, so the word only pushes the model name out of the two visible lines
function displayTitle(title) {
  const short = title.replace(/^barefoot\s+/i, "");
  return short.charAt(0).toLocaleUpperCase("cs") + short.slice(1);
}

// Within a product the shop title prefix ("Barefoot dětské tenisky Koel - ") repeats, the rest tells offers apart
function offerTitle(offer) {
  const match = offer.title.match(/\bkoel(?:4kids)?\s+-\s+(.+)/i);
  return match && !offer.second_hand ? match[1] : displayTitle(offer.title);
}

// the section heading already says where shoes come from, so cards show only the condition of second-hand ones
function offerMeta(offer) {
  return offer.second_hand ? (offer.condition ?? "použité") : "";
}

function offerPriceText(offer) {
  const prices = new Set(offer.variants.map((v) => v.price));
  const from = !state.size && prices.size > 1 ? "od " : "";
  return from + formatPrice(priceFor(offer, state.size));
}

/** Size → inner length × width table, or null when the shop has not measured any of the sizes. */
function dimensionsNode(offers) {
  const rows = innerDimensions(offers, state.size);
  if (rows.length === 0) return null;
  const wrapper = document.createElement("div");
  wrapper.className = "dims";
  const list = document.createElement("dl");
  list.className = "dims-list";
  for (const { size, length, width } of rows) {
    const row = document.createElement("div");
    const dt = document.createElement("dt");
    dt.textContent = `Velikost ${formatSize(size)}`;
    const dd = document.createElement("dd");
    dd.textContent = `${length}x${width}mm`;
    dd.setAttribute("aria-label", `vnitřní délka ${length} mm, šířka ${width} mm`);
    row.append(dt, dd);
    list.append(row);
  }
  wrapper.append(list);
  return wrapper;
}

/** Inner dimensions where the shop measured them, otherwise the sizes as text. */
function fillSizes(container, offers, fallbackText) {
  const dims = dimensionsNode(offers);
  if (dims) container.replaceChildren(dims);
  else container.textContent = fallbackText;
}

// only the shop's colors of one model are grouped, so several offers are always variants from the shop
function offerCountText(offers) {
  return `${offers.length} ${plural(offers.length, "varianta", "varianty", "variant")}`;
}

function colorsOf(offers) {
  const colors = new Set(offers.flatMap((o) => o.colors));
  return data.vocabulary.colors.filter((c) => colors.has(c));
}

/** In each section the card shows a photo of that kind: the cheapest from the shop, or the best second-hand one. */
// new offers by price; second-hand by condition, best first, then price
function offerRank(offer) {
  return offer.second_hand ? usedRank(offer, state.size) : [0, priceFor(offer, state.size)];
}

const byRank = (a, b) => {
  const [x, y] = [offerRank(a), offerRank(b)];
  return x[0] - y[0] || x[1] - y[1];
};

function coverOffer(offers, kind) {
  const ofKind = offers.filter((o) => o.second_hand === (kind === "used") && o.image).sort(byRank);
  return ofKind[0] ?? offers.find((o) => o.image);
}

function sourceName(offer) {
  return offer.source === "bosonozka" ? "na Bosonožce" : "na Vinted";
}

function renderCard(product, kind) {
  const node = el.template.content.firstElementChild.cloneNode(true);
  const { offers } = product;
  const single = offers.length === 1 ? offers[0] : null;
  const cover = coverOffer(offers, kind);

  const img = node.querySelector("img");
  if (cover) img.src = cover.image;
  else img.remove();
  node.querySelector(".card-photo").classList.add(cover && !cover.second_hand ? "card-photo-shop" : "card-photo-used");

  const name = single ? displayTitle(single.title) : `Koel ${product.name}`;
  const price = node.querySelector(".card-price");
  const meta = node.querySelector(".card-meta");
  const sizes = node.querySelector(".card-sizes");
  if (single) {
    price.textContent = offerPriceText(single);
    meta.textContent = offerMeta(single);
    fillSizes(sizes, [single], sizesText(single));
  } else {
    price.textContent = `od ${formatPrice(sectionPrice(product, state.size, kind === "used"))}`;
    fillSizes(sizes, offers, state.size ? `Velikost ${formatSize(state.size)}` : sizeRangeText(offers));
  }
  if (!meta.textContent) meta.remove();

  // the whole card shows the photo big; a model shows photos of all its variants, starting with this one
  const action = document.createElement("button");
  action.type = "button";
  action.className = "card-action";
  action.textContent = name;
  action.setAttribute("aria-haspopup", "dialog");
  // the number of variants is on the icon only, so the label keeps it for screen readers
  const details = [name, price.textContent, single ? offerMeta(single) : offerCountText(offers)].filter(Boolean).join(", ");
  action.setAttribute("aria-label", `${details}, ${single ? "zvětšit fotku" : "fotky všech variant"}`);
  action.addEventListener("click", () => openViewer(product, cover, action));
  node.querySelector(".card-title").append(action);

  const open = node.querySelector(".card-open");
  const target = single ?? cover ?? offers[0];
  open.href = target.url;
  open.setAttribute("aria-label", `Otevřít ${single ? "" : "nejlevnější variantu "}${sourceName(target)} v novém okně`);
  open.title = `Otevřít ${sourceName(target)}`;

  if (!single) {
    const variants = node.querySelector(".card-variants");
    variants.hidden = false;
    variants.querySelector(".card-variants-count").textContent = offers.length;
    variants.setAttribute("aria-label", `Zobrazit ${offerCountText(offers)}`);
    variants.title = "Varianty";
    variants.addEventListener("click", () => openProduct(product, variants));
  }

  const colors = colorsOf(offers);
  const dots = node.querySelector(".card-colors");
  if (colors.length > 1) {
    for (const color of colors.slice(0, 8)) {
      const dot = document.createElement("span");
      dot.className = "swatch swatch-small";
      dot.style.background = SWATCHES[color] ?? "transparent";
      dot.title = color;
      dots.append(dot);
    }
    if (colors.length > 8) dots.append(`+${colors.length - 8}`);
  } else {
    dots.remove();
  }
  return node;
}

// --- Product with several offers ---------------------------------------------------

let productOpener = null;

function renderOffer(offer) {
  const node = el.offerTemplate.content.firstElementChild.cloneNode(true);
  const link = node.querySelector(".offer");
  link.href = offer.url;
  const img = node.querySelector("img");
  if (offer.image) img.src = offer.image;
  else img.remove();
  node.querySelector(".offer-photo").classList.add(offer.second_hand ? "offer-photo-used" : "offer-photo-shop");
  node.querySelector(".offer-price").textContent = offerPriceText(offer);
  node.querySelector(".offer-title").textContent = offerTitle(offer);
  const meta = node.querySelector(".offer-meta");
  meta.textContent = offerMeta(offer);
  if (!meta.textContent) meta.remove();
  fillSizes(node.querySelector(".offer-sizes"), [offer], sizesText(offer));
  return node;
}

// new from the shop first, cheapest first, then second-hand from the best condition, cheapest first within it
function sortedOffers(product) {
  return [...product.offers].sort((a, b) => a.second_hand - b.second_hand || byRank(a, b) || a.id.localeCompare(b.id));
}

function openProduct(product, opener) {
  productOpener = opener;
  const offers = sortedOffers(product);
  el.productHeading.textContent = `Koel ${product.name}`;
  const filtered = activeFilterCount() > 0 || state.size;
  el.productSummary.textContent = `Bosonožka, ${offerCountText(offers)}${state.size ? ` ve velikosti ${formatSize(state.size)}` : ""}${filtered ? ", jen co odpovídá filtrům" : ""}.`;
  el.offers.replaceChildren(...offers.map(renderOffer));
  el.productDialog.showModal();
  el.offers.parentElement.scrollTop = 0;
}

// --- Photo viewer: one big photo, or photos of all variants of a model to swipe through ------------

let viewerOpener = null;

function renderSlide(offer, index, all) {
  const node = el.slideTemplate.content.firstElementChild.cloneNode(true);
  const img = node.querySelector("img");
  if (offer.image_large || offer.image) {
    img.src = offer.image_large || offer.image;
    img.alt = displayTitle(offer.title);
  } else {
    img.remove();
  }
  if (all.length > 1) node.setAttribute("aria-label", `${index + 1} z ${all.length}`);
  node.querySelector(".slide-price").textContent = offerPriceText(offer);
  node.querySelector(".slide-title").textContent = all.length > 1 ? offerTitle(offer) : displayTitle(offer.title);
  const meta = node.querySelector(".slide-meta");
  meta.textContent = offerMeta(offer);
  if (!meta.textContent) meta.remove();
  fillSizes(node.querySelector(".slide-sizes"), [offer], sizesText(offer));
  const link = node.querySelector(".slide-link");
  link.href = offer.url;
  link.textContent = `Otevřít ${sourceName(offer)}`;
  return node;
}

function viewerIndex() {
  const width = el.viewerSlides.clientWidth || 1;
  return Math.round(el.viewerSlides.scrollLeft / width);
}

function updateViewerCounter() {
  const count = el.viewerSlides.children.length;
  const index = viewerIndex();
  el.viewerCounter.textContent = count > 1 ? `${index + 1} / ${count}` : "";
  el.viewerPrev.disabled = index <= 0;
  el.viewerNext.disabled = index >= count - 1;
}

function showSlide(index) {
  const smooth = !matchMedia("(prefers-reduced-motion: reduce)").matches;
  el.viewerSlides.scrollTo({ left: index * el.viewerSlides.clientWidth, behavior: smooth ? "smooth" : "instant" });
}

function openViewer(product, start, opener) {
  viewerOpener = opener;
  const offers = sortedOffers(product);
  el.viewer.setAttribute("aria-label", offers.length > 1 ? `Fotky variant Koel ${product.name}` : `Fotka: ${displayTitle(offers[0].title)}`);
  el.viewerSlides.replaceChildren(...offers.map(renderSlide));
  el.viewerPrev.hidden = el.viewerNext.hidden = offers.length < 2;
  el.viewer.showModal();
  el.viewerSlides.scrollTo({ left: Math.max(0, offers.indexOf(start)) * el.viewerSlides.clientWidth, behavior: "instant" });
  updateViewerCounter();
}

function setupViewer() {
  el.viewerClose.addEventListener("click", () => el.viewer.close());
  el.viewerPrev.addEventListener("click", () => showSlide(viewerIndex() - 1));
  el.viewerNext.addEventListener("click", () => showSlide(viewerIndex() + 1));
  el.viewerSlides.addEventListener("scroll", updateViewerCounter, { passive: true });
  el.viewer.addEventListener("keydown", (event) => {
    if (event.key === "ArrowLeft") showSlide(viewerIndex() - 1);
    else if (event.key === "ArrowRight") showSlide(viewerIndex() + 1);
    else return;
    event.preventDefault();
  });
  el.viewer.addEventListener("close", () => {
    if (viewerOpener?.isConnected) viewerOpener.focus();
    viewerOpener = null;
    el.viewerSlides.replaceChildren();
  });
}

function renderMore({ focus = false } = {}) {
  const cards = usedQueue.slice(rendered, rendered + PAGE_SIZE).map((product) => renderCard(product, "used"));
  el.sections.used.list.append(...cards);
  rendered += cards.length;
  el.more.hidden = rendered >= usedQueue.length;
  // after a click the button may disappear or move, so keyboard and screen reader users continue at the first new card
  if (focus && cards.length) cards[0].querySelector(".card-action").focus({ preventScroll: true });
}

function listingTitle() {
  const types = [...state.types];
  return types.length ? types.join(", ") : "Všechny boty";
}

function update() {
  el.size.value = state.size ?? "";
  if (el.size.value !== (state.size ?? "")) el.size.value = "";

  visible = filterProducts(products, state);
  const { shop, used } = splitSections(visible, state);
  usedQueue = used;
  for (const [kind, list] of [["shop", shop], ["used", used]]) {
    const { section, list: ul, count } = el.sections[kind];
    section.hidden = list.length === 0;
    count.textContent = `(${list.length.toLocaleString("cs-CZ")})`;
    ul.replaceChildren();
  }
  el.sections.shop.list.append(...shop.map((product) => renderCard(product, "shop")));
  rendered = 0;
  renderMore();

  const count = activeFilterCount();
  el.filterCount.hidden = count === 0;
  el.filterCount.textContent = count;
  el.openFilters.setAttribute("aria-label", count ? `Filtry, aktivních ${count}` : "Filtry");
  el.summary.textContent = visible.length
    ? `Nalezeno ${countLabel(visible.length)}${state.size ? ` ve velikosti ${state.size.replace(".", ",")}` : ""}`
    : "Takové boty teď nikde nejsou. Zkus zrušit některý filtr.";
  el.showResults.textContent = `Zobrazit ${countLabel(visible.length)}`;
  renderActiveFilters();
  renderFilters();
  el.listingHeading.textContent = listingTitle();
  document.title = `${listingTitle()} – ${TITLE}`;
}

function route({ focus = false } = {}) {
  const home = isHome(location.hash);
  el.home.hidden = !home;
  el.listing.hidden = home;
  el.productDialog.close();
  el.viewer.close();
  if (home) {
    el.dialog.close();
    document.title = TITLE;
    renderHome();
  } else {
    // a link without a size (a bookmark, a shared link) gets the size remembered from earlier visits
    state = listingState(location.hash, storedSize());
    if (listingHash(state) !== location.hash) history.replaceState(null, "", listingHash(state));
    update();
  }
  if (focus) {
    window.scrollTo(0, 0);
    (home ? el.homeHeading : el.listingHeading).focus({ preventScroll: true });
  }
}

setupControls();
setupViewer();
route();
