# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.osv import expression


class PromotionCodeUsageAllocation(models.Model):
    """
    Represents one receivable journal item (``account.move.line``) a
    ``promotion_code_usage`` wants reduced by one of its own journal
    entries.

    'Source' selects which of the usage's own two journal entries is
    consumed against 'Journal Item': the voucher user's own
    ('customer') or the promotion code's referrer own ('referrer').
    Opening the usage runs its own '_30_reconcile' hook, which
    reconciles each row's own journal entry receivable line against
    'Journal Item' in '_order' (grouped by 'Source'), stores the
    first ``account.partial.reconcile`` created on 'Partial
    Reconcile', and stops consuming a given journal entry once that
    journal entry's own residual reaches zero -- rows reached
    afterwards keep an empty 'Partial Reconcile' and a zero
    'Amount Reconciled'. Cancelling the usage undoes every
    reconciliation created this way and clears 'Partial Reconcile'
    again (see the usage's own '_05_unreconcile' hook).
    """

    _name = "promotion_code_usage_allocation"
    _inherit = [
        "mixin.many2one_configurator",
    ]
    _description = "Promotion Code Usage - Allocation"
    _order = "usage_id, sequence, id"

    usage_id = fields.Many2one(
        string="# Usage",
        comodel_name="promotion_code_usage",
        required=True,
        ondelete="cascade",
        help="Promotion code usage this allocation row belongs to.",
    )
    sequence = fields.Integer(
        string="Sequence",
        required=True,
        default=5,
        help="Order this row's own 'Journal Item' is consumed in, "
        "among the rows sharing the same 'Source', when the usage "
        "opens.",
    )
    source = fields.Selection(
        string="Source",
        selection=[
            ("customer", "Voucher User"),
            ("referrer", "Referrer"),
        ],
        default="customer",
        required=True,
        help="Which of the usage's own two journal entries is "
        "reconciled against 'Journal Item': the voucher user's own "
        "('Voucher User'), or the promotion code's referrer own "
        "('Referrer').",
    )
    move_line_id = fields.Many2one(
        string="Journal Item",
        comodel_name="account.move.line",
        required=True,
        ondelete="restrict",
        domain=[
            ("account_id.reconcile", "=", True),
            ("parent_state", "=", "posted"),
            ("reconciled", "=", False),
            ("amount_residual", ">", 0),
        ],
        help="Receivable journal item to reduce with this usage's "
        "own journal entry. Only posted, reconcilable, not yet fully "
        "reconciled journal items with a positive residual amount "
        "are selectable.",
    )
    move_id = fields.Many2one(
        string="Journal Entry",
        comodel_name="account.move",
        related="move_line_id.move_id",
        help="Journal entry 'Journal Item' belongs to.",
    )
    account_id = fields.Many2one(
        string="Account",
        comodel_name="account.account",
        related="move_line_id.account_id",
        help="Account of 'Journal Item'.",
    )
    partner_id = fields.Many2one(
        string="Partner",
        comodel_name="res.partner",
        related="move_line_id.partner_id",
        help="Partner of 'Journal Item'.",
    )
    currency_id = fields.Many2one(
        string="Currency",
        comodel_name="res.currency",
        related="move_line_id.currency_id",
        store=True,
        help="Currency of 'Journal Item', empty when it is posted "
        "in the company currency. Allocations of a "
        "foreign-currency 'Journal Item' are rejected when the "
        "usage opens.",
    )
    company_currency_id = fields.Many2one(
        string="Company Currency",
        comodel_name="res.currency",
        related="move_line_id.company_currency_id",
        store=True,
        help="Company currency of 'Journal Item', also the "
        "currency 'Amount Residual' and 'Amount Reconciled' are "
        "expressed in.",
    )
    amount_residual = fields.Monetary(
        string="Amount Residual",
        currency_field="company_currency_id",
        related="move_line_id.amount_residual",
        help="Residual amount still due on 'Journal Item', before "
        "this usage's own reconciliation runs.",
    )
    partial_reconcile_id = fields.Many2one(
        string="Partial Reconcile",
        comodel_name="account.partial.reconcile",
        readonly=True,
        copy=False,
        help="First ``account.partial.reconcile`` created by the "
        "usage's own '_30_reconcile' hook when this row's own "
        "'Journal Item' was reconciled against the journal entry. "
        "Empty while the usage has not opened yet, or when the "
        "journal entry ran out of residual before reaching this "
        "row.",
    )
    amount_reconciled = fields.Monetary(
        string="Amount Reconciled",
        currency_field="company_currency_id",
        compute="_compute_amount_reconciled",
        store=True,
        compute_sudo=True,
        help="Amount actually reconciled against 'Journal Item': "
        "'Partial Reconcile''s own 'Amount', or zero while empty.",
    )
    allowed_account_ids = fields.Many2many(
        string="Allowed Accounts",
        comodel_name="account.account",
        compute="_compute_allowed_account_ids",
        store=False,
        compute_sudo=True,
        help="Accounts 'Journal Item' is allowed to sit on, resolved "
        "from '# Usage''s own promotion type through its 'Allocation "
        "Account Selection Method'. Used only to filter 'Journal "
        "Item' on this row's own form/tree view -- never displayed.",
    )

    def name_get(self):
        """Compose the name shown when a row is picked from a Many2one.

        :return: list of ``(id, "<usage number> - <source> - <journal
            entry number>")``, with ``/`` standing in for a missing
            number
        """
        result = []
        for record in self:
            sources = dict(record._fields["source"]._description_selection(record.env))
            name = "%s - %s - %s" % (
                record.usage_id.name or "/",
                sources.get(record.source, ""),
                record.move_line_id.move_id.name or "/",
            )
            result.append((record.id, name))
        return result

    @api.model
    def _name_search(
        self, name, args=None, operator="ilike", limit=100, name_get_uid=None
    ):
        """Search rows by their usage number or journal entry number.

        :param name: the text typed by the user
        :param args: extra domain to apply on top of the text search
        :param operator: comparison operator for the text search
        :param limit: maximum number of rows returned
        :param name_get_uid: user whose access rights apply
        :return: ids of the matching rows
        """
        if not name or operator in expression.NEGATIVE_TERM_OPERATORS:
            return super()._name_search(
                name,
                args=args,
                operator=operator,
                limit=limit,
                name_get_uid=name_get_uid,
            )
        domain = [
            "|",
            ("usage_id.name", operator, name),
            ("move_line_id.move_id.name", operator, name),
        ]
        return self._search(
            expression.AND([domain, args or []]),
            limit=limit,
            access_rights_uid=name_get_uid,
        )

    @api.depends("partial_reconcile_id.amount")
    def _compute_amount_reconciled(self):
        """Compute the amount actually reconciled by this row.

        :return: nothing; assigns ``amount_reconciled``
        """
        for record in self:
            result = 0.0
            if record.partial_reconcile_id:
                result = record.partial_reconcile_id.amount
            record.amount_reconciled = result

    @api.depends("usage_id.type_id")
    def _compute_allowed_account_ids(self):
        """Resolve the accounts allowed by this row's own promotion type.

        Delegates to the m2o configurator on '# Usage''s own 'Type'
        (see ``mixin.many2one_configurator``). While 'Type' is empty
        (mis. a row created before its usage has one), falls back to
        every reconcilable account rather than ``search([])`` or an
        empty result -- 'reconcile' is a hard technical boundary that
        holds regardless of type configuration, unlike the "no
        restriction" default documented for other m2o configurators.

        :return: nothing; assigns ``allowed_account_ids``
        """
        Account = self.env["account.account"]  # pylint: disable=invalid-name
        for record in self:
            result = Account.search([("reconcile", "=", True)])
            if record.usage_id.type_id:
                type_id = record.usage_id.type_id
                result = record._m2o_configurator_get_filter(
                    object_name="account.account",
                    method_selection=(type_id.allocation_account_selection_method),
                    manual_recordset=type_id.allocation_account_ids,
                    domain=type_id.allocation_account_domain,
                    python_code=type_id.allocation_account_python_code,
                )
            record.allowed_account_ids = result

    @api.constrains(
        "usage_id",
        "move_line_id",
        "source",
    )
    def _check_move_line_unique(self):
        """Reject a 'Journal Item' allocated twice under one 'Source'.

        :raises ValidationError: when another row of the same
            '# Usage' and 'Source' already targets the same
            'Journal Item'
        """
        for record in self:
            if not record._check_move_line_unique_condition():
                error_message = (
                    _(
                        """
Context: Set journal item on promotion code usage allocation
Database ID: %s
Problem: Journal item '%s' is already allocated under Source '%s' \
for this usage
Solution: Choose a different journal item, or remove the duplicate \
allocation row
"""
                    )
                    % (
                        record.id,
                        record.move_line_id.display_name,
                        record.source,
                    )
                )
                raise ValidationError(error_message)

    def _check_move_line_unique_condition(self):
        """Check no sibling row duplicates this row's own key.

        :return: ``True`` when no other row of the same '# Usage'
            and 'Source' targets the same 'Journal Item'
        """
        self.ensure_one()
        domain = [
            ("id", "!=", self.id),
            ("usage_id", "=", self.usage_id.id),
            ("source", "=", self.source),
            ("move_line_id", "=", self.move_line_id.id),
        ]
        return self.search_count(domain) == 0

    @api.constrains(
        "usage_id",
        "move_line_id",
        "source",
    )
    def _check_move_line_not_taken_by_other_usage(self):
        """Reject a 'Journal Item' already allocated by another usage.

        A journal item can only be allocated by one usage that is
        still alive, whatever 'Source' either row carries: a second
        usage would otherwise only fail when it is opened, once the
        first one has consumed the residual amount.

        :raises ValidationError: when a row of another usage, whose
            'Status' is neither 'Cancelled' nor 'Rejected', already
            targets the same 'Journal Item'
        """
        for record in self:
            if not record._check_move_line_not_taken_by_other_usage_condition():
                owner = record._get_other_usage_allocations()[:1].usage_id
                error_message = (
                    _(
                        """
Context: Set journal item on promotion code usage allocation
Database ID: %s
Problem: Journal item '%s' is already allocated by usage '%s'
Solution: Choose a different journal item, or cancel or reject usage '%s' \
first
"""
                    )
                    % (
                        record.id,
                        record.move_line_id.display_name,
                        owner.display_name,
                        owner.display_name,
                    )
                )
                raise ValidationError(error_message)

    def _check_move_line_not_taken_by_other_usage_condition(self):
        """Check no other living usage holds this row's 'Journal Item'.

        :return: ``True`` when no row of another usage that is neither
            cancelled nor rejected targets the same 'Journal Item'
        """
        self.ensure_one()
        return not self._get_other_usage_allocations()

    def _get_other_usage_allocations(self):
        """Find rows of other living usages on this row's 'Journal Item'.

        Searched with ``sudo`` because one journal item can only be
        consumed once, whether or not the current user may see the
        usage that holds it.

        :return: ``promotion_code_usage_allocation`` records of other
            usages that are neither cancelled nor rejected
        """
        self.ensure_one()
        domain = [
            ("usage_id", "!=", self.usage_id.id),
            ("move_line_id", "=", self.move_line_id.id),
            ("usage_id.state", "not in", ["cancel", "reject"]),
        ]
        return self.sudo().search(domain)

    @api.constrains(
        "usage_id",
        "move_line_id",
    )
    def _check_move_line_promotion_object(self):
        """Require 'Journal Item' to be an eligible line of this
        row's own side reference document, when that document
        carries ``mixin.promotion_object``.

        Which document that is follows 'Source': a 'Referrer' row is
        measured against '# Usage''s own 'Referrer Reference
        Document', falling back to its 'Reference Document' when the
        referrer's own field is empty, so usages carrying a single
        document keep behaving as they did before that field existed.

        Reference documents that do not carry the mixin are left
        unconstrained by this rule, preserving the pre-existing
        behaviour of open-synergy/ssi-promotion#29.

        :raises ValidationError: via
            ``_check_move_line_promotion_object_condition`` when
            'Journal Item' is not part of the reference document's
            own ``_get_promotion_move_lines()``
        """
        for record in self:
            if not record._check_move_line_promotion_object_condition():
                error_message = (
                    _(
                        """
Context: Set journal item on promotion code usage allocation
Database ID: %s
Problem: Journal item '%s' is not an eligible journal item of \
reference document '%s'
Solution: Choose a journal item returned by the reference \
document's own '_get_promotion_move_lines' (reconcilable account, \
posted move, positive residual)
"""
                    )
                    % (
                        record.id,
                        record.move_line_id.display_name,
                        record._get_promotion_object_reference().display_name,
                    )
                )
                raise ValidationError(error_message)

    def _get_promotion_object_reference(self):
        """Resolve the reference document this row is measured
        against.

        :return: '# Usage''s own document for this row's own
            'Source', as resolved by
            ``promotion_code_usage._get_effective_document_reference``
        """
        self.ensure_one()
        return self.usage_id._get_effective_document_reference(
            referrer=self.source == "referrer"
        )

    def _check_move_line_promotion_object_condition(self):
        """Check 'Journal Item' passes its own side reference
        document's promotion object contract.

        :return: ``True`` when this row's own side reference document
            is empty, its model does not carry
            ``mixin.promotion_object``, or 'Journal Item' is part of
            its own ``_get_promotion_move_lines()``
        """
        self.ensure_one()
        reference = self._get_promotion_object_reference()
        if not reference:
            return True
        if "promotion_usage_ids" not in reference._fields:
            return True
        return self.move_line_id in reference._get_promotion_move_lines()

    def _reconcile(self, receivable_move_line):
        """Reconcile this row's own 'Journal Item' against a journal
        entry receivable line.

        No-op when 'Partial Reconcile' is already set. Combines
        'Journal Item' with ``receivable_move_line`` and calls
        ``account.move.line.reconcile()``, then stores the first
        ``account.partial.reconcile`` it created on 'Partial
        Reconcile'.

        :param receivable_move_line: the journal entry's own
            receivable ``account.move.line`` to reconcile 'Journal
            Item' against
        :return: nothing
        """
        self.ensure_one()
        if self.partial_reconcile_id:
            return
        result = (self.move_line_id + receivable_move_line).reconcile()
        partials = result.get("partials")
        if partials:
            self.partial_reconcile_id = partials[:1]
