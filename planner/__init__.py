# Copyright 2026 Kamal Nady
#
# This program is free software: you can redistribute it and/or modify it under the terms of
# the GNU Affero General Public License as published by the Free Software Foundation,
# version 3 of the License only.
#
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY;
# without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
# See the GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License along with this
# program. If not, see <https://www.gnu.org/licenses/>.
NAME = 'planner'
PRODUCT = 'Unblocker'
VERSION = '0.2.2'
AUTHOR = 'Kamal Nady'
REPOSITORY = 'https://github.com/DandelionBold/unblocker'

def version_text():
    return '%s %s - created by %s - %s' % (NAME, VERSION, AUTHOR, REPOSITORY)

def credit_text():
    return '%s - created by %s' % (PRODUCT, AUTHOR)

def address_text():
    return REPOSITORY.split('://', 1)[-1]
