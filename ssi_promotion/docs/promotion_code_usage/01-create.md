# Create Promotion Code Usage

> **Module:** `ssi_promotion`
>
> **Model:** `promotion_code_usage`
>
> **Menu:** Promotion ‣ Usages
>
> **Actor:** user in group _Usages — User_
>
> **State:** `—` → `draft`
>
> **Inline Actions:** `action_populate_allocation` (Populate Allocation)

## Pre-Condition

- **Data:** An existing `promotion_code` whose own Status is **Open**.
- **Data:** A posted `account.move.line` receivable journal item to allocate —
  reconcilable account, not yet fully reconciled, positive residual, in the company
  currency — if a row is to be added on the **Allocation** tab.
- **Access:** User is in group _Usages — User_.

## Flow

1. Open the **Promotion ‣ Usages** menu.
2. Click the **New** button. **(14.0: "Create")**
3. Fill in the required fields:
   - **Promotion Code** _(required)_: Select the `promotion_code` this usage redeems.
     Only codes whose own Status is **Open** can be selected.
   - **Voucher User** _(required)_: Select the partner who redeemed the promotion code.
   - **Usage Date** _(required)_: Defaults to today. Change if needed.
   - **Reference Document**: Optional. Select the document (e.g. a sale order or an
     invoice) this usage is attached to. The chosen document's model must be listed in
     **Promotion Code**'s own Promotion Type's Allowed Reference Models.
4. Review the values automatically computed once **Promotion Code** is selected — on the
   **Discount** tab:

   - **Discount Amount**: Automatically computed from **Promotion Code**'s own discount
     rule.

   On the **Accounting** tab:

   - **Recognition Method**: Automatically filled from **Promotion Code**'s own
     Promotion Type. Change if needed.
   - **Recognition Date**: Automatically filled from **Usage Date**. Change if needed.
   - **Deferred Account** _(required if **Recognition Method** is **Deferred**)_: Shown
     only when **Recognition Method** is **Deferred**. Automatically filled from
     **Promotion Code**'s own Promotion Type once **Promotion Code** is selected. Change
     if needed.
   - **Recognition Journal**: Shown only when **Recognition Method** is **Deferred**.
     Automatically filled from **Promotion Code**'s own Promotion Type once **Promotion
     Code** is selected. Change if needed.

5. Optional: open the **Allocation** tab to list receivable journal items this usage's
   own accounting entry should be reconciled against once approved. Two ways to fill it
   in:

   - Click **Populate Allocation** to fill it automatically from **Reference
     Document**'s own outstanding receivable journal item(s) (skipping any journal item
     already listed). This only works while **Reference Document** is set to a document
     whose own model supports it (e.g. a posted `account.move`); otherwise it fails with
     an error explaining why. Without it, **Allocations** stays whatever was entered
     manually — approving this usage still works, but its own accounting entry is only
     reconciled against the rows actually present.
   - Or add a row manually and fill in:
     - **Source** _(required)_: **Voucher User** or **Referrer** — which of this usage's
       own two accounting entries is consumed against this row. Defaults to **Voucher
       User**.
     - **Journal Item** _(required)_: Select the receivable `account.move.line` to
       reduce.
     - **Sequence**: Order this row is consumed in among rows sharing the same
       **Source**. Defaults to 5.

   A row is rejected when its **Journal Item** is already allocated by another usage
   that is not **Cancelled** or **Rejected**.

6. Click **Save**.

## Post-Condition

- A new record is created in **Draft** status.
