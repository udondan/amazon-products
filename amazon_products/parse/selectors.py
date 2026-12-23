"""The CSS selectors of all pages, so a change of Amazon's markup only needs a change here."""

# Pages that are not the requested one
CAPTCHA = ["form[action*='validateCaptcha']", "#captchacharacters", "img[src*='/captcha/']"]
SIGN_IN = ["form[name='signIn']", "#ap_email", "#ap_password", "#auth-mfa-otpcode"]

# Search results page
SEARCH_MAIN_SLOT = ".s-main-slot"
SEARCH_RESULT = "[data-component-type='s-search-result'][data-asin]"
SEARCH_RESULT_SPONSORED = ".puis-sponsored-label-text"
SEARCH_RESULT_SPONSORED_CLASS = "AdHolder"
SEARCH_RESULT_TITLE = "[data-cy='title-recipe'] a h2, [data-cy='title-recipe'] h2"
SEARCH_RESULT_TITLE_DIFFERENTIATORS = "[data-cy='title-recipe'] .title-differentiators"
SEARCH_RESULT_IMAGE = "img.s-image"
SEARCH_RESULT_PRICE = "[data-cy='price-recipe'] .a-price:not(.a-text-price) .a-offscreen"
SEARCH_RESULT_LIST_PRICE = "[data-cy='price-recipe'] .a-price[data-a-strike]"
SEARCH_RESULT_UNIT_PRICE = "[data-cy='price-recipe'] .a-price.a-text-price:not([data-a-strike])"
PRICE_TEXT = ".a-offscreen"
SEARCH_RESULT_SAVINGS = "[data-cy='price-recipe'] .s-promotion-highlight-color"
SEARCH_RESULT_REVIEWS = "[data-cy='reviews-block']"
SEARCH_RESULT_RATING = "[data-cy='reviews-block'] .a-icon-alt"
SEARCH_RESULT_RATING_COUNT = "[data-cy='reviews-block'] a[aria-label]"
SEARCH_RESULT_SECONDARY_TEXT = "[data-cy='reviews-block'] span.a-color-secondary"
SEARCH_RESULT_PRIME = "i.a-icon-prime"
SEARCH_RESULT_BADGES = [
    ".a-badge-text",
    ".rio-badge-component [role='group']",
    "[data-cy='reviews-block'] .puis-bold-weight-text",
]
SEARCH_RESULT_COUPON = ".s-coupon-unclipped"
SEARCH_RESULT_DELIVERY = "[data-cy='delivery-recipe'] .udm-primary-delivery-message"
SEARCH_RESULT_DELIVERY_RECIPE = "[data-cy='delivery-recipe']"
SEARCH_RESULT_OTHER_OFFERS = "[data-cy='secondary-offer-recipe']"
SEARCH_RESULT_INFO = "[data-component-type='s-result-info-bar'] h1"
SEARCH_NEXT_PAGE = "a.s-pagination-next"
SEARCH_CATEGORIES = "#searchDropdownBox option"
SEARCH_SORTS = "#s-result-sort-select option"

# Filters of the search results page
FILTERS = "#s-refinements"
FILTER_GROUP_TITLE = "[id$='-title']"
#: Groups without title element, e.g. the price: a container ``filter-KEY`` with a heading
FILTER_GROUP_CONTAINER = "[id^='filter-']"
FILTER_GROUP_HEADING = ".sf-refinement-heading"
FILTER_OPTION_LINK = "a.s-navigation-item"
FILTER_OPTION_CHECKED = "input[type='checkbox'][checked]"
DEPARTMENTS = "#departments"
DEPARTMENT_OPTION = "li[id^='n/']"

# Product page
PRODUCT_TITLE = "#productTitle"
PRODUCT_BYLINE = ["#bylineInfo", "#visitStoreDesktopUrl"]
PRODUCT_BREADCRUMBS = "#wayfinding-breadcrumbs_feature_div li a"
PRODUCT_PRICE_BLOCK = "#corePriceDisplay_desktop_feature_div"
#: The price to pay, whose ``.a-offscreen`` is empty: its visible parts (symbol, whole and fraction) make the price.
PRODUCT_PRICE = "#corePriceDisplay_desktop_feature_div .priceToPay [aria-hidden='true']"
PRODUCT_PRICE_FALLBACK = (
    "#corePrice_feature_div .a-price .a-offscreen, #corePrice_desktop .apexPriceToPay .a-offscreen"
)
PRODUCT_LIST_PRICE = "#corePriceDisplay_desktop_feature_div .basisPrice"
PRODUCT_LIST_PRICE_LABEL = ".apex-basisprice-label"
PRODUCT_SAVINGS = "#corePriceDisplay_desktop_feature_div .savingsPercentage"
PRODUCT_UNIT_PRICE = "#corePriceDisplay_desktop_feature_div .pricePerUnit"
PRODUCT_COUPON = ".couponLabelText"
PRODUCT_DEAL = "#dealBadgeSupportingText"
PRODUCT_PROMOTIONS = "#promoPriceBlockMessage_feature_div [id^='promoMessage']"
PRODUCT_AVAILABILITY = "#availability"
PRODUCT_DELIVERY = "#mir-layout-DELIVERY_BLOCK-slot-PRIMARY_DELIVERY_MESSAGE_LARGE"
PRODUCT_FASTEST_DELIVERY = "#mir-layout-DELIVERY_BLOCK-slot-SECONDARY_DELIVERY_MESSAGE_LARGE"
PRODUCT_SELLER = "#merchantInfoFeature_feature_div"
PRODUCT_SHIPS_FROM = "#fulfillerInfoFeature_feature_div"
PRODUCT_OFFER_LABEL = ".offer-display-feature-label"
PRODUCT_OFFER_TEXT = ".offer-display-feature-text-message"
PRODUCT_SELLER_LINK = "#sellerProfileTriggerId"
PRODUCT_OTHER_OFFERS = "#aod-ingress-link, #olpLinkWidget_feature_div a"
PRODUCT_RATING = "#acrPopover .a-icon-alt"
PRODUCT_RATING_COUNT = "#acrCustomerReviewText"
PRODUCT_HISTOGRAM_ROW = "#histogramTable li"
#: The label of a row of the histogram: the link of the stars, or its stand-in or the hidden text if there are no
#: ratings to link.
PRODUCT_HISTOGRAM_LABEL = "a[aria-label], [role='link'][aria-label], .a-offscreen"
PRODUCT_BOUGHT_PAST_MONTH = "#social-proofing-faceout-title-tk_bought"
PRODUCT_BADGES = ["#acBadge_feature_div .mvt-ac-badge-rectangle"]
PRODUCT_FEATURES = "#feature-bullets li .a-list-item"
PRODUCT_DESCRIPTION = "#productDescription"
#: The tables of technical details and product information
PRODUCT_DETAIL_ROWS = "#prodDetails tr, #productOverview_feature_div tr"
PRODUCT_DETAIL_BULLETS = "#detailBullets_feature_div li"
PRODUCT_DETAIL_BULLET_NAME = ".a-text-bold"
PRODUCT_BEST_SELLERS_RANK = "li"
PRODUCT_VARIATIONS = "[id^='inline-twister-row-']"
PRODUCT_VARIATIONS_ID_PREFIX = "inline-twister-row-"
PRODUCT_VARIATION_TITLE = "[id^='inline-twister-dim-title-']"
PRODUCT_VARIATION_OPTION = "li[data-asin]"
PRODUCT_VARIATION_OPTION_IMAGE = "img[alt]"
PRODUCT_MAIN_IMAGE = "#landingImage"
PRODUCT_IMAGES = "#altImages img"
PRODUCT_REVIEW = "[data-hook='review'][id]"
PRODUCT_REVIEW_AUTHOR = ".a-profile-name"
PRODUCT_REVIEW_RATING = (
    "[data-hook='review-star-rating'] .a-icon-alt, [data-hook='cmps-review-star-rating'] .a-icon-alt"
)
PRODUCT_REVIEW_TITLE = "[data-hook='reviewTitle'], [data-hook='review-title']"
#: The stars within the title of a review on the page of all reviews.
PRODUCT_REVIEW_TITLE_STARS = "[data-hook='review-star-rating']"
PRODUCT_REVIEW_DATE = "[data-hook='review-date']"
PRODUCT_REVIEW_VARIANT = "[data-hook='format-strip']"
PRODUCT_REVIEW_VERIFIED = "[data-hook='avp-badge']"
PRODUCT_REVIEW_TEXT = "[data-hook='reviewRichContentContainer'], [data-hook='review-body']"
PRODUCT_REVIEW_HELPFUL = "[data-hook='helpful-vote-statement']"
PRODUCT_REVIEW_IMAGE = "img[data-hook='review-image-tile']"

# The page of all reviews of a product (/product-reviews/ASIN), and the next pages, which a button loads
REVIEWS_LIST = "#cm_cr-review_list"
REVIEWS_PRODUCT_LINK = "[data-hook='product-link']"
REVIEWS_RATING = "[data-hook='rating-out-of-text']"
REVIEWS_RATING_COUNT = "[data-hook='total-review-count']"
#: The number of reviews that match the filters, e.g. "256 matching customer reviews".
REVIEWS_COUNT = "[data-hook='cr-filter-info-review-rating-count']"
#: The button that loads the next page. Its attributes hold the token of the next page, see ReviewsPaging.
REVIEWS_SHOW_MORE = "[data-hook='show-more-button']"
#: The settings of the page as JSON: the path the next pages are posted to and the token they need.
REVIEWS_STATE = "#cr-state-object[data-state]"
#: The parts of the page that a later page updates: the list it appends its reviews to, and the bar with the button.
REVIEWS_STREAM_LIST = REVIEWS_LIST
REVIEWS_STREAM_PAGING = "#cm_cr-pagination_bar"
#: The scripts with the data of the page that builds its reviews from JSON: the product with its reviews and the path
#: of the next page, and the token the next page needs.
REVIEWS_DATA = "script#arp-bootstrap"
REVIEWS_HOST_DATA = "script#arp-host-bootstrap"

# All offers of a product (/gp/product/ajax/aodAjaxMain)
OFFERS_CONTAINER = "#aod-container"
OFFERS_TITLE = "#aod-asin-title-text"
OFFERS_TOTAL = "#aod-total-offer-count"
#: The featured offer and the others. Their ids are repeated in every offer.
OFFERS = "#aod-pinned-offer, #aod-offer"
OFFERS_FEATURED_ID = "aod-pinned-offer"
OFFER_CONDITION = "#aod-offer-heading"
OFFER_CONDITION_COMMENT = "#aod-condition-container .expandable-expanded-text"
OFFER_PRICE = ".apex-pricetopay-value [aria-hidden='true']"
OFFER_LIST_PRICE = ".apex-basisprice-value .a-offscreen"
OFFER_UNIT_PRICE = ".apex-priceperunit-value"
OFFER_PROMOTIONS = "[id^='aod-offer-promotion'] [id^='promoMessage']"
OFFER_DELIVERY = "#mir-layout-DELIVERY_BLOCK-slot-PRIMARY_DELIVERY_MESSAGE_LARGE"
OFFER_DELIVERY_PRICE = "[data-csa-c-delivery-price]"
OFFER_PRIME = "i.a-icon-prime"
OFFER_SHIPS_FROM = "#aod-offer-shipsFrom .a-col-right > span"
OFFER_SOLD_BY = "#aod-offer-soldBy .a-col-right > a, #aod-offer-soldBy .a-col-right > span"
OFFER_SELLER_LINK = "#aod-offer-soldBy a[href*='seller=']"
OFFER_SELLER_RATING = "#aod-offer-seller-rating .a-icon-alt"
OFFER_SELLER_RATING_COUNT = "#aod-offer-seller-rating [id^='seller-rating-count']"

# The profile of a seller (/sp?seller=ID)
SELLER_NAME = "#seller-name"
SELLER_SUMMARY = "#seller-info-feedback-summary"
#: The ratings over periods, by the period they are of.
SELLER_RATINGS = {
    "30 days": "#rating-thirty",
    "90 days": "#rating-ninety",
    "12 months": "#rating-year",
    "lifetime": "#rating-lifetime",
}
SELLER_RATING_STARS = "[id^='effective-timeperiod-rating-'][id$='-description']"
SELLER_RATING_COUNT = "[id$='-num']"
SELLER_HISTOGRAM_ROW = "#seller-feedback-summary-histogram tr[id^='star']"
SELLER_HISTOGRAM_SHARE = "[role='progressbar'][aria-valuenow]"
SELLER_PHONE = "#seller-contact-phone"
SELLER_DETAILS = "#page-section-detail-seller-info .a-row"
SELLER_DETAIL_NAME = ".a-text-bold"
SELLER_DETAIL_ADDRESS_CLASS = "indent-left"
SELLER_FEEDBACK = "#feedback-table .feedback-row:not(.feedback-row-template)"
SELLER_FEEDBACK_RATING = ".feedback-stars .a-icon-alt"
SELLER_FEEDBACK_TEXT = ".feedback-main .feedback-text"
SELLER_FEEDBACK_AUTHOR = ".feedback-main .feedback-rater"
SELLER_FEEDBACK_AMAZON_MESSAGE = ".feedback-main .feedback-suppressed > span:not(.a-text-bold)"
SELLER_FEEDBACK_RESPONSE = ".feedback-response .feedback-text"
#: The full text of a long text, which also has a shortened copy.
EXPANDED_TEXT = ".expandable-expanded-text"
