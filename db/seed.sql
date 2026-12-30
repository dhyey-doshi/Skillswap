-- Sample seed data for SkillSwap MVP demo
-- Run against your target database (e.g., railway or skillswap).

INSERT IGNORE INTO Categories (name) VALUES
    ('Technology'),
    ('Creative Arts'),
    ('Languages'),
    ('Practical Skills');

INSERT IGNORE INTO Skills (category_id, name)
SELECT category_id, 'Python Programming' FROM Categories WHERE name = 'Technology';

INSERT IGNORE INTO Skills (category_id, name)
SELECT category_id, 'Graphic Design' FROM Categories WHERE name = 'Creative Arts';

INSERT IGNORE INTO Skills (category_id, name)
SELECT category_id, 'SQL & Databases' FROM Categories WHERE name = 'Technology';

INSERT IGNORE INTO Skills (category_id, name)
SELECT category_id, 'Public Speaking' FROM Categories WHERE name = 'Practical Skills';
