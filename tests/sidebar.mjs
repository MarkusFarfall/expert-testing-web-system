import {expect} from '@playwright/test';
import assert from 'node:assert/strict';

const storageKey = 'ktpp_sidebar_collapsed';
const collapseLabel = 'Свернуть боковую панель';
const expandLabel = 'Развернуть боковую панель';

export async function checkSidebar({page, context, base, check}) {
  const nav = page.locator('#main-navigation');
  const toggle = page.locator('.sidebar-toggle');
  const main = page.locator('.main-area');
  const expectWidth = async width => {
    await expect(nav).toHaveCSS('width', `${width}px`);
    await expect(main).toHaveCSS('margin-left', `${width}px`);
  };

  await page.setViewportSize({width: 1440, height: 1000});
  await page.goto(base + '/');
  await check('desktop sidebar: animated icon rail, named links and accessible toggle', async () => {
    await expect(toggle).toHaveAccessibleName(collapseLabel);
    await expect(toggle).toHaveAttribute('aria-controls', 'main-navigation');
    await expect(toggle).toHaveAttribute('aria-expanded', 'true');
    await expectWidth(288);
    await expect(page.locator('.metric-card strong').first()).toHaveText('2');
    await page.screenshot({path: '.artifacts/ui/sidebar-expanded.png', animations: 'disabled'});
    await toggle.click();
    await expect(toggle).toHaveAccessibleName(expandLabel);
    await expect(toggle).toHaveAttribute('aria-expanded', 'false');
    await expect(toggle).toBeFocused();
    await expectWidth(88);
    assert.ok((await nav.evaluate(el => getComputedStyle(el).transitionProperty)).includes('width'));
    assert.ok((await main.evaluate(el => getComputedStyle(el).transitionProperty)).includes('margin-left'));
    assert.equal(await page.evaluate(key => localStorage.getItem(key), storageKey), '1');
    await expect(nav.locator('.brand-emblem')).toBeVisible();
    await expect(nav.locator('.brand-copy')).toBeHidden();
    const labels = ['Обзор платформы', 'Пройти тестирование', 'Банк вопросов', 'Мои результаты', 'Реестр документов', 'Помощь и поддержка', 'Администратору'];
    for (const label of labels) {
      const link = nav.getByRole('link', {name: label, exact: true});
      await expect(link).toBeVisible();
      await expect(link).toHaveAttribute('title', label);
      await expect(link.locator('svg').first()).toBeVisible();
    }
    await expect(nav.getByRole('link', {name: labels[0], exact: true})).toHaveAttribute('aria-current', 'page');
    await page.screenshot({path: '.artifacts/ui/sidebar-collapsed.png', animations: 'disabled'});
  });

  await check('compact navigation: every route works without horizontal overflow', async () => {
    for (const [label, route] of [
      ['Пройти тестирование', '/testing'], ['Банк вопросов', '/questions'],
      ['Мои результаты', '/results'], ['Реестр документов', '/documents'],
      ['Помощь и поддержка', '/help'], ['Администратору', '/admin'], ['Обзор платформы', '/'],
    ]) {
      const link = nav.getByRole('link', {name: label, exact: true});
      await link.click();
      await expect(page).toHaveURL(new RegExp(`${route === '/' ? '/' : route + '/?'}$`));
      await expect(page.locator('h1').first()).toBeVisible();
      await expect(link).toHaveAttribute('aria-current', 'page');
      await expectWidth(88);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    }
  });

  await check('sidebar preference: reload persistence and Enter/Space keyboard controls', async () => {
    await page.reload();
    await expect(toggle).toHaveAccessibleName(expandLabel);
    await expectWidth(88);
    await toggle.focus();
    await page.keyboard.press('Enter');
    await expect(toggle).toHaveAccessibleName(collapseLabel);
    await expectWidth(288);
    await page.reload();
    await expect(toggle).toHaveAccessibleName(collapseLabel);
    await expectWidth(288);
    await toggle.focus();
    await page.keyboard.press('Space');
    await expect(toggle).toHaveAccessibleName(expandLabel);
    await expectWidth(88);
  });

  await check('sidebar preference synchronizes between tabs and handles storage reset', async () => {
    const other = await context.newPage();
    try {
      await other.goto(base + '/');
      await other.getByRole('button', {name: expandLabel, exact: true}).click();
      await expect(toggle).toHaveAccessibleName(collapseLabel);
      await expectWidth(288);
      await toggle.click();
      await expect(other.getByRole('button', {name: expandLabel, exact: true})).toBeVisible();
      await other.evaluate(() => localStorage.clear());
      await expect(toggle).toHaveAccessibleName(collapseLabel);
      await expectWidth(288);
    } finally { await other.close(); }
  });

  await check('compact sidebar fits narrow desktops, short windows and enlarged text', async () => {
    await toggle.click();
    await page.getByRole('button', {name: 'Версия с увеличенным шрифтом'}).click();
    await expect(page.locator('html')).toHaveClass(/big-text/);
    for (const width of [1100, 1280, 1440]) {
      await page.setViewportSize({width, height: 560});
      await expectWidth(88);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), `compact overflow at ${width}`);
      assert.ok(await nav.evaluate(el => el.scrollWidth <= el.clientWidth + 1), `sidebar overflow at ${width}`);
      const admin = nav.getByRole('link', {name: 'Администратору', exact: true});
      await admin.focus();
      await expect(admin).toBeInViewport();
    }
    await page.getByRole('button', {name: 'Версия с увеличенным шрифтом'}).click();
  });

  await check('desktop collapse is independent from the mobile drawer at the breakpoint', async () => {
    for (const width of [1099, 390, 320]) {
      await page.setViewportSize({width, height: 844});
      await expect(toggle).toBeHidden();
      await expect(main).toHaveCSS('margin-left', '0px');
      await expect(nav).toHaveAttribute('inert', '');
      await page.getByRole('button', {name: 'Открыть меню', exact: true}).click();
      await expect(nav).not.toHaveAttribute('inert', '');
      await expect(nav.locator('.nav-label').first()).toBeVisible();
      await expect(nav.locator('.brand-copy')).toBeVisible();
      await expect(nav.locator('.nav-item').first()).not.toHaveAttribute('title');
      assert.equal(await page.evaluate(key => localStorage.getItem(key), storageKey), '1');
      await nav.getByRole('link', {name: 'Помощь и поддержка', exact: true}).click();
      await expect(nav).toHaveAttribute('inert', '');
    }
    await page.getByRole('button', {name: 'Открыть меню', exact: true}).click();
    await page.setViewportSize({width: 1100, height: 844});
    await expectWidth(88);
    await expect(page.locator('.sidebar-overlay')).toHaveCount(0);
    assert.equal(await page.evaluate(() => document.body.style.overflow), '');
    await page.setViewportSize({width: 390, height: 844});
    await expect(nav.locator('.brand')).toBeFocused();
    await page.keyboard.press('Escape');
    await expect(nav).toHaveAttribute('inert', '');
    await page.setViewportSize({width: 1440, height: 1000});
    await toggle.click();
    await expectWidth(288);
  });

  await check('sidebar toggle still works when storage reads or writes are blocked', async () => {
    for (const methods of [['setItem'], ['getItem', 'setItem']]) {
      const isolated = await context.newPage();
      try {
        await isolated.addInitScript(({key, methods}) => {
          for (const method of methods) {
            const original = Storage.prototype[method];
            Storage.prototype[method] = function (name, ...args) {
              if (name === key) throw new DOMException('Storage blocked for test', 'SecurityError');
              return original.call(this, name, ...args);
            };
          }
        }, {key: storageKey, methods});
        await isolated.goto(base + '/');
        await isolated.getByRole('button', {name: collapseLabel, exact: true}).click();
        await expect(isolated.locator('.sidebar')).toHaveCSS('width', '88px');
        await isolated.getByRole('button', {name: expandLabel, exact: true}).click();
        await expect(isolated.locator('.sidebar')).toHaveCSS('width', '288px');
      } finally { await isolated.close(); }
    }
  });

  await check('sidebar respects reduced motion and does not leave a print margin', async () => {
    await page.emulateMedia({reducedMotion: 'reduce'});
    await toggle.click();
    await expectWidth(88);
    for (const target of [nav, main]) {
      assert.ok(await target.evaluate(el => getComputedStyle(el).transitionDuration.split(',').every(time => parseFloat(time) <= 0.001)));
    }
    await page.emulateMedia({media: 'print', reducedMotion: 'reduce'});
    await expect(nav).toBeHidden();
    await expect(main).toHaveCSS('margin-left', '0px');
    await page.emulateMedia({media: 'screen', reducedMotion: 'reduce'});
    await toggle.click();
    await expectWidth(288);
    await page.emulateMedia({reducedMotion: 'no-preference'});
  });
}
