# Contract: the monthly limit in the environment file

```json
{
  "app_environment": {
    "monitoring": {
      "monthly_model_budget": 50
    }
  }
}
```

| Value | Effect |
| --- | --- |
| Not set or `null` | No budget is planned. An existing one is deleted |
| More than 0 | One budget for the account with the models, with e-mails at 80 % and 100 % |
| 0 or less | The plan fails with an explanation |
| A misspelled name in `monitoring` | The environment check in CI fails with `unknown_key` |

The number is in the currency in which Azure bills the subscription. The e-mails go to
`monitoring.action_group.email_receivers`. The budget stops nothing and counts no other cost.

Compatibility: Existing environment files stay valid and get no budget. An older version of the code ignores the setting, and its next deployment would try to delete the budget, which the older delivery blocks. So take the setting out and deploy before going back to an older version.
