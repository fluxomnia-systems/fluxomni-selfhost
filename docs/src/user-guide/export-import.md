# Export / Import

Use **Export / Import** to move route definitions between Fluxomni instances, restore route settings you have reviewed, or save a copy before major changes.

Open **Settings**, then **Export / Import**. Use it to back up all routes and to preview an import. To export one route, use **Export route** on its route page.

## Export route definitions

Choose the export scope, then download or copy the generated JSON. Store exported files securely: route definitions can contain destination addresses and operational configuration.

Use an export before changing many routes or when preparing a migration. The export contains route-definition data; it does not create accounts or restore passwords on import.

## Preview an import

1. Open **Settings**, then **Export / Import**, and go to the import part.
2. Paste exported JSON or upload a `.json` file.
3. Select the import options, then preview the proposed changes.
4. Review every route, settings change, warning, and error before applying.

The preview simulates changes before Fluxomni saves them. Outputs are matched by destination URL, so changing a destination can appear as one output removed and another created.

## Apply changes safely

By default, import preserves definitions that are not present in the submitted JSON. Select **Replace existing definitions** only when the imported JSON is intended to remove definitions missing from the JSON.

If the preview includes dangerous changes, type `APPLY` to enable **Apply**. If imported owner IDs do not exist on the destination instance, you can preview a username-based owner mapping for existing local users.

After applying, download or copy the import report and confirm the affected routes in [Routes](routes.md).

## Next steps

- [Routes](routes.md) — verify inputs, outputs, and execution after an import
- [Settings](settings.md#users) — review local users and route ownership
- [Backup & Restore](../getting-started/backup.md) — back up application state and `.env`, not only route definitions
