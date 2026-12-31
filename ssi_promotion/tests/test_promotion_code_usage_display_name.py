# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo_yaml_test import YamlTransactionCase

from odoo.tests import tagged


@tagged("post_install", "-at_install")
class TestPromotionCodeUsageDisplayName(YamlTransactionCase):
    """Display name and name search of models without a ``name`` field.

    Covers ``promotion_code_usage_allocation`` and
    ``promotion_code_usage_recognition_line``. Written in plain Python
    because a scenario step cannot assert a method's return value
    (trigger P1, limitation L-01).
    """

    def setUp(self):
        """Create one usage carrying an allocation and a recognition line."""
        super().setUp()
        self.admin = self.env.ref("base.user_admin")
        income_account = self._create_account(
            "NAMEGET-INC", "account.data_account_type_revenue"
        )
        deferred_account = self._create_account(
            "NAMEGET-DEF", "account.data_account_type_current_assets"
        )
        journal = self.env["account.journal"].create(
            {"name": "Name Get Journal", "code": "NMGET", "type": "sale"}
        )
        product = self.env["product.product"].create(
            {
                "name": "Name Get Product",
                "type": "service",
                "property_account_income_id": income_account.id,
            }
        )
        promotion_type = self.env["promotion_type"].create(
            {
                "name": "Name Get Type",
                "code": "/",
                "discount_usage_id": self.env.ref(
                    "ssi_product_usage_account_type.product_usage_type_income"
                ).id,
                "discount_type": "fixed",
                "discount_amount": 500.0,
                "journal_id": journal.id,
                "product_id": product.id,
                "account_id": income_account.id,
                "recognition_method": "deferred",
                "deferred_account_id": deferred_account.id,
                "recognition_journal_id": journal.id,
            }
        )
        code = self.env["promotion_code"].create(
            {
                "name": "NAMEGET-CODE",
                "type_id": promotion_type.id,
                "user_id": self.admin.id,
            }
        )
        self._run_workflow(code)
        customer = self.env["res.partner"].create({"name": "Name Get Customer"})
        usage = self.env["promotion_code_usage"].create(
            {
                "name": "NAMEGET-USAGE",
                "promotion_code_id": code.id,
                "partner_id": customer.id,
                "user_id": self.admin.id,
                "deferred_account_id": deferred_account.id,
                "recognition_journal_id": journal.id,
            }
        )
        self._run_workflow(usage)
        invoice = self.env["account.move"].create(
            {
                "name": "NAMEGET-INVOICE",
                "move_type": "out_invoice",
                "partner_id": customer.id,
                "journal_id": journal.id,
                "invoice_line_ids": [
                    (
                        0,
                        0,
                        {
                            "product_id": product.id,
                            "quantity": 1,
                            "price_unit": 1000.0,
                            "name": "Name Get Invoice Line",
                            "account_id": income_account.id,
                        },
                    )
                ],
            }
        )
        invoice.action_post()
        self.allocation = self.env["promotion_code_usage_allocation"].create(
            {
                "usage_id": usage.id,
                "move_line_id": invoice.line_ids.filtered(
                    lambda line: line.account_id.internal_type == "receivable"
                ).id,
            }
        )
        recognition = self.env["promotion_code_usage_recognition"].create(
            {
                "name": "NAMEGET-RECOGNITION",
                "usage_id": usage.id,
                "date": usage.date,
                "amount": usage.amount_to_recognize,
                "journal_id": journal.id,
                "user_id": self.admin.id,
            }
        )
        self.line = self.env["promotion_code_usage_recognition_line"].create(
            {
                "recognition_id": recognition.id,
                "line_type": "customer",
                "amount": recognition.amount,
                "debit_account_id": income_account.id,
            }
        )

    def _create_account(self, code, type_xml_id):
        """Create one account of the given account type.

        :param code: account code, also used in the account name
        :param type_xml_id: XML ID of the account type
        :return: the created ``account.account`` record
        """
        return self.env["account.account"].create(
            {
                "code": code,
                "name": "Name Get %s" % code,
                "user_type_id": self.env.ref(type_xml_id).id,
            }
        )

    def _run_workflow(self, record):
        """Confirm then approve ``record`` as ``admin``.

        :param record: the recordset to confirm and approve
        :return: nothing
        """
        record.with_user(self.admin).action_confirm()
        record.invalidate_cache()
        record.with_user(self.admin).action_approve_approval()

    def _search_ids(self, record, name):
        """Run ``name_search`` on the record's model.

        :param record: record giving the model to search
        :param name: the text typed by the user
        :return: list of ids found
        """
        return [result[0] for result in record.name_search(name)]

    def test_allocation_display_name(self):
        """Name a row by usage, source and journal entry (P1, L-01)."""
        self.assertEqual(
            self.allocation.display_name,
            "NAMEGET-USAGE - Voucher User - NAMEGET-INVOICE",
        )

    def test_recognition_line_display_name(self):
        """Name a line by recognition and line type (P1, L-01)."""
        self.assertEqual(self.line.display_name, "NAMEGET-RECOGNITION - Customer")

    def test_allocation_name_search(self):
        """Find a row by usage or journal entry number (P1, L-01)."""
        self.assertIn(
            self.allocation.id,
            self._search_ids(self.allocation, "NAMEGET-USAGE"),
        )
        self.assertIn(
            self.allocation.id,
            self._search_ids(self.allocation, "NAMEGET-INVOICE"),
        )
        self.assertEqual(self._search_ids(self.allocation, "NO-SUCH-TEXT"), [])

    def test_recognition_line_name_search(self):
        """Find a line by its recognition number (P1, L-01)."""
        self.assertIn(
            self.line.id,
            self._search_ids(self.line, "NAMEGET-RECOGNITION"),
        )
        self.assertEqual(self._search_ids(self.line, "NO-SUCH-TEXT"), [])
