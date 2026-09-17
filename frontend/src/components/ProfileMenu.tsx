import { useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { CircleUserRound, LifeBuoy, LogOut, Settings } from 'lucide-react'
import { Dropdown, MenuDivider, MenuItem } from './dropdown'
import { useAuth } from '../context/AuthContext'

export default function ProfileMenu() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { fullName, email, role, logout } = useAuth()

  const initials = (fullName || 'U')
    .split(' ')
    .map((w) => w[0])
    .slice(0, 2)
    .join('')
    .toUpperCase()

  const doLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <Dropdown panelClass="w-64" ariaLabel={t('header.profile')} trigger={() => (
      <div className="flex h-9 w-9 items-center justify-center rounded-full bg-primary text-sm font-bold text-primary-foreground ring-2 ring-primary/20">
        {initials}
      </div>
    )}>
      {(close) => (
        <>
          <div className="border-b border-border px-3.5 py-3">
            <div className="text-sm font-semibold">{fullName || '—'}</div>
            <div className="truncate text-xs text-muted-foreground">{email || '—'}</div>
            <div className="mt-1.5 chip bg-accent text-accent-foreground">
              {role === 'ADMIN' ? t('profile_menu.role_admin') : t('profile_menu.role_user')}
            </div>
          </div>
          <MenuItem onClick={() => { close(); navigate('/profile') }}>
            <Settings size={16} /> {t('profile_menu.settings')}
          </MenuItem>
          <MenuItem onClick={() => { close(); navigate('/help') }}>
            <LifeBuoy size={16} /> {t('profile_menu.help_support')}
          </MenuItem>
          <MenuDivider />
          <MenuItem danger onClick={doLogout}>
            <LogOut size={16} /> {t('profile_menu.logout')}
          </MenuItem>
        </>
      )}
    </Dropdown>
  )
}
