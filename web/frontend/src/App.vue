<script setup>
import { ref, onMounted, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { 
  Document, 
  Folder, 
  Upload, 
  Warning, 
  ArrowDown, 
  ArrowRight,
  Menu as MenuIcon,
  User,
  Setting,
  DataAnalysis,
  Files,
  InfoFilled,
  DocumentCopy,
  Lock,
  Key,
  Search,
  Timer,
  CircleClose,
  WarnTriangleFilled,
  Aim,
  Grid
} from '@element-plus/icons-vue'
import hljs from 'highlight.js'
import 'highlight.js/styles/github.css'

// 全局状态管理
const globalState = ref({
  currentUser: null,
  isLoggedIn: false,
  userRole: 'user', // 'admin', 'user'
  activeMenuItem: 'project-analysis'
})

// 5种缺陷类型定义 - 新配色方案
const defectTypes = {
  uninit: {
    name: '未初始化内存使用',
    description: '检测使用未初始化变量的情况',
    icon: '⚠️',
    color: '#FF9500',
    severity: 'warning'
  },
  heapoob: {
    name: '堆缓冲区溢出',
    description: '检测堆分配内存的越界访问',
    icon: '💥',
    color: '#FF3B30',
    severity: 'error'
  },
  concroob: {
    name: '具体数组越界访问',
    description: '检测数组的具体索引越界',
    icon: '📊',
    color: '#FF3B30',
    severity: 'error'
  },
  userinput: {
    name: '用户输入污点分析',
    description: '检测用户输入在敏感操作中的使用',
    icon: '🔍',
    color: '#FF9500',
    severity: 'warning'
  },
  uaf: {
    name: 'Use-After-Free 漏洞',
    description: '检测释放后使用的内存访问',
    icon: '💀',
    color: '#FF3B30',
    severity: 'error'
  }
}

// 菜单项定义
const menuItems = [
  {
    id: 'project-analysis',
    label: '新增项目',
    icon: Files,
    component: 'ProjectAnalysis'
  },
  {
    id: 'defect-display',
    label: '缺陷分析',
    icon: InfoFilled,
    component: 'DefectDisplay'
  },
  {
    id: 'report-export',
    label: '报告导出',
    icon: DocumentCopy,
    component: 'ReportExport'
  },
  {
    id: 'personal-settings',
    label: '个人设置',
    icon: Setting,
    component: 'PersonalSettings'
  }
]

// 用户管理状态
const authState = ref({
  showLoginDialog: false,
  showRegisterDialog: false,
  loginForm: {
    username: '',
    password: ''
  },
  registerForm: {
    username: '',
    password: '',
    confirmPassword: '',
    email: ''
  }
})

// 个人设置状态
const personalSettingsState = ref({
  showChangePasswordDialog: false,
  showDeleteAccountDialog: false,
  changePasswordForm: {
    oldPassword: '',
    newPassword: '',
    confirmPassword: ''
  },
  deleteAccountForm: {
    password: ''
  }
})


const showChangePasswordDialog = ref(false)
const showDeleteAccountDialog = ref(false)

const fileList = ref([])
const fileTree = ref([])
const analyzing = ref(false)
const analysisResult = ref(null)
const fileContents = ref(new Map())  // 存储文件内容的Map
const activeNames = ref([])
const uploadRef = ref(null)
const dialogVisible = ref(false)
const selectedIssue = ref(null)
const isDragover = ref(false)
const fileLineRanges = ref(new Map())  // 存储每个文件的行号范围
const activeFile = ref(null)
const expandedFiles = ref(new Set())

const generateDefaultProjectName = () => {
  const now = new Date()
  return `分析_${now.getFullYear()}${(now.getMonth() + 1).toString().padStart(2, '0')}${now.getDate().toString().padStart(2, '0')}_${now.getHours().toString().padStart(2, '0')}${now.getMinutes().toString().padStart(2, '0')}${now.getSeconds().toString().padStart(2, '0')}`
}


const projectName = ref(generateDefaultProjectName())
const timeLimit = ref(120)  // 默认120秒


const defectDisplayState = ref({
  currentView: 'current', // 'current' 或 'history'
  analysisHistory: [],
  selectedHistoryId: null,
  loadingHistory: false,
  showDeleteDialog: false,
  deletingHistoryId: null,
  deletingProjectName: ''
})


const login = async () => {
  if (!authState.value.loginForm.username || !authState.value.loginForm.password) {
    ElMessage.error('请输入用户名和密码')
    return
  }

  try {
    const response = await fetch('http://localhost:8000/api/auth/login', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        username: authState.value.loginForm.username,
        password: authState.value.loginForm.password
      })
    })

    const result = await response.json()

    if (response.ok && result.access_token) {
      localStorage.setItem('access_token', result.access_token)
      localStorage.setItem('token_type', result.token_type)
      
      globalState.value.currentUser = result.user_info
      globalState.value.isLoggedIn = true
      globalState.value.userRole = result.user_info.role
      
      authState.value.showLoginDialog = false
      authState.value.loginForm = { username: '', password: '' }
      
      ElMessage.success('登录成功')
    } else {
      ElMessage.error(result.detail || '登录失败')
    }
  } catch (error) {
    console.error('登录失败:', error)
    ElMessage.error('网络错误，请稍后重试')
  }
}

const register = async () => {
  const form = authState.value.registerForm
  if (!form.username || !form.password || !form.email) {
    ElMessage.error('请填写完整信息')
    return
  }
  if (form.password !== form.confirmPassword) {
    ElMessage.error('两次密码输入不一致')
    return
  }

  try {
    const response = await fetch('http://localhost:8000/api/auth/register', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        username: form.username,
        email: form.email,
        password: form.password,
        full_name: form.username // 默认使用用户名作为全名，角色由后端默认设置为user
      })
    })

    const result = await response.json()

    if (response.ok) {
      ElMessage.success('注册成功，请登录')
      authState.value.showRegisterDialog = false
      authState.value.registerForm = {
        username: '',
        password: '',
        confirmPassword: '',
        email: ''
      }
    } else {
      ElMessage.error(result.detail || '注册失败')
    }
  } catch (error) {
    console.error('注册失败:', error)
    ElMessage.error('网络错误，请稍后重试')
  }
}

const logout = async () => {
  // 检查登录状态
  if (!globalState.value.isLoggedIn) {
    ElMessage.warning('您尚未登录')
    return
  }

  try {
    const token = localStorage.getItem('access_token')
    
    if (token) {
      // 调用后端登出API
      await fetch('http://localhost:8000/api/auth/logout', {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json',
        }
      })
    }
  } catch (error) {
    console.error('登出请求失败:', error)
  } finally {
    // 清理本地状态
    localStorage.removeItem('access_token')
    localStorage.removeItem('token_type')
    
    globalState.value.currentUser = null
    globalState.value.isLoggedIn = false
    globalState.value.userRole = 'user'
    globalState.value.activeMenuItem = 'project-analysis'
    
    ElMessage.success('已退出登录')
  }
}

// 处理用户下拉菜单命令
const handleUserCommand = (command) => {
  if (command === 'changePassword') {
    // 直接打开修改密码对话框
    showChangePasswordDialog.value = true
  } else if (command === 'logout') {
    // 调用退出登录函数
    logout()
  }
}

// 修改密码
const changePassword = async () => {
  // 检查登录状态
  if (!globalState.value.isLoggedIn) {
    ElMessage.error('请先登录')
    showChangePasswordDialog.value = false
    authState.value.showLoginDialog = true
    return
  }

  const form = personalSettingsState.value.changePasswordForm
  
  if (!form.oldPassword || !form.newPassword || !form.confirmPassword) {
    ElMessage.error('请填写完整信息')
    return
  }
  
  if (form.newPassword !== form.confirmPassword) {
    ElMessage.error('新密码和确认密码不一致')
    return
  }

  if (form.oldPassword === form.newPassword) {
    ElMessage.error('新密码不能与当前密码相同')
    return
  }
  
  if (form.newPassword.length < 6) {
    ElMessage.error('新密码长度至少6位')
    return
  }
  
  try {
    const token = localStorage.getItem('access_token')
    const response = await fetch('http://localhost:8000/api/auth/change-password', {
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        old_password: form.oldPassword,
        new_password: form.newPassword
      })
    })
    
    const result = await response.json()
    
    if (response.ok) {
      ElMessage.success('密码修改成功')
      showChangePasswordDialog.value = false
      personalSettingsState.value.changePasswordForm = {
        oldPassword: '',
        newPassword: '',
        confirmPassword: ''
      }
    } else {
      ElMessage.error(result.detail || '密码修改失败')
    }
  } catch (error) {
    console.error('修改密码失败:', error)
    ElMessage.error('修改密码失败')
  }
}

// 注销账号
const deleteAccount = async () => {
  // 检查登录状态
  if (!globalState.value.isLoggedIn) {
    ElMessage.error('请先登录')
    showDeleteAccountDialog.value = false
    authState.value.showLoginDialog = true
    return
  }

  const password = personalSettingsState.value.deleteAccountForm.password
  
  if (!password) {
    ElMessage.error('请输入密码确认')
    return
  }
  
  try {
    const token = localStorage.getItem('access_token')
    const response = await fetch('http://localhost:8000/api/auth/delete-account', {
      method: 'DELETE',
      headers: {
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        password: password
      })
    })
    
    const result = await response.json()
    
    if (response.ok) {
      ElMessage.success('账号注销成功')
      showDeleteAccountDialog.value = false
      
      // 清理本地状态并跳转到首页
      localStorage.removeItem('access_token')
      localStorage.removeItem('token_type')
      globalState.value.currentUser = null
      globalState.value.isLoggedIn = false
      globalState.value.userRole = 'user'
      globalState.value.activeMenuItem = 'project-analysis'
    } else {
      ElMessage.error(result.detail || '账号注销失败')
    }
  } catch (error) {
    console.error('注销账号失败:', error)
    ElMessage.error('注销账号失败')
  }
}

// 导出当前分析报告
const exportReport = async (format) => {
  if (!analysisResult.value || !analysisResult.value.summary) {
    ElMessage.error('暂无分析结果可导出')
    return
  }

  try {
    ElMessage.info(`正在生成${format.toUpperCase()}格式报告...`)
    
    // 准备导出数据
    const exportData = {
      analysisData: {
        projectName: projectName.value || '未命名项目',
        ...analysisResult.value
      },
      options: {}
    }

    const response = await fetch(`http://localhost:8000/api/export-report/${format}`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(exportData)
    })

    if (response.ok) {

      const contentDisposition = response.headers.get('Content-Disposition')
      let filename = `代码分析报告.${format}`
      if (contentDisposition) {

        const utf8FilenameMatch = contentDisposition.match(/filename\*=UTF-8''(.+)/)
        if (utf8FilenameMatch) {
          try {
            filename = decodeURIComponent(utf8FilenameMatch[1])
          } catch (e) {
            console.warn('文件名解码失败:', e)
          }
        } else {

          const filenameMatch = contentDisposition.match(/filename=(.+)/)
          if (filenameMatch) {
            filename = filenameMatch[1]
          }
        }
      }
      

      const contentType = response.headers.get('Content-Type')
      if (contentType && contentType.includes('text/html') && filename.endsWith('.pdf')) {
        filename = filename.replace('.pdf', '.html')
        console.log('检测到HTML内容，文件名已调整为:', filename)
      }

      // 下载文件
      const blob = await response.blob()
      const url = window.URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = filename
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      window.URL.revokeObjectURL(url)

      ElMessage.success(`${format.toUpperCase()}报告导出成功`)
    } else {
      const errorData = await response.json()
      ElMessage.error(errorData.detail || '导出失败')
    }
  } catch (error) {
    console.error('导出报告失败:', error)
    ElMessage.error('导出报告失败，请检查网络连接')
  }
}

// 导出历史分析报告
const exportHistoryReport = async (historyId, format) => {
  if (!globalState.value.isLoggedIn) {
    ElMessage.error('请先登录')
    return
  }

  try {
    ElMessage.info(`正在生成${format.toUpperCase()}格式历史报告...`)
    
    const token = localStorage.getItem('access_token')
    const response = await fetch(`http://localhost:8000/api/analysis-history/${historyId}/export/${format}`, {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${token}`,
      }
    })

    if (response.ok) {

      const contentDisposition = response.headers.get('Content-Disposition')
      let filename = `历史分析报告.${format}`
      if (contentDisposition) {

        const utf8FilenameMatch = contentDisposition.match(/filename\*=UTF-8''(.+)/)
        if (utf8FilenameMatch) {
          try {
            filename = decodeURIComponent(utf8FilenameMatch[1])
          } catch (e) {
            console.warn('文件名解码失败:', e)
          }
        } else {

          const filenameMatch = contentDisposition.match(/filename=(.+)/)
          if (filenameMatch) {
            filename = filenameMatch[1]
          }
        }
      }
      

      const contentType = response.headers.get('Content-Type')
      if (contentType && contentType.includes('text/html') && filename.endsWith('.pdf')) {
        filename = filename.replace('.pdf', '.html')
        console.log('检测到HTML内容，文件名已调整为:', filename)
      }


      const blob = await response.blob()
      const url = window.URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = filename
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      window.URL.revokeObjectURL(url)

      ElMessage.success(`${format.toUpperCase()}历史报告导出成功`)
    } else {
      const errorData = await response.json()
      ElMessage.error(errorData.detail || '导出历史报告失败')
    }
  } catch (error) {
    console.error('导出历史报告失败:', error)
    ElMessage.error('导出历史报告失败，请检查网络连接')
  }
}

// 菜单切换
const switchMenu = (menuId) => {
  const menuItem = menuItems.find(item => item.id === menuId)
  if (menuItem && menuItem.requireAuth && !globalState.value.isLoggedIn) {
    ElMessage.warning('请先登录')
    authState.value.showLoginDialog = true
    return
  }
  if (menuItem && menuItem.requireRole && globalState.value.userRole !== menuItem.requireRole) {
    ElMessage.warning('权限不足')
    return
  }
  globalState.value.activeMenuItem = menuId
}


const canAccessMenu = (menuItem) => {
  if (menuItem.requireAuth && !globalState.value.isLoggedIn) {
    return false
  }
  if (menuItem.requireRole && globalState.value.userRole !== menuItem.requireRole) {
    return false
  }
  return true
}

// 预定义的框架列表
const frameworkOptions = [
  {
    language: 'c',
    label: 'C',
    frameworks: [
      { label: 'GTK', value: 'gtk' },
      { label: 'SDL', value: 'sdl' },
      { label: 'libevent', value: 'libevent' },
      { label: 'libuv', value: 'libuv' },
      { label: 'OpenSSL', value: 'openssl' },
      { label: 'GStreamer', value: 'gstreamer' },
      { label: 'cURL', value: 'curl' },
      { label: 'zlib', value: 'zlib' },
      { label: 'OpenCV', value: 'opencv_c' },
      { label: 'POSIX Threads (pthreads)', value: 'pthreads' },
      { label: 'APR', value: 'apr' },
    ]
  },
  {
    language: 'c++',
    label: 'C++',
    frameworks: [
      { label: 'Qt', value: 'qt' },
      { label: 'STL', value: 'stl' },
      { label: 'Boost', value: 'boost' },
      { label: 'Poco', value: 'poco' },
      { label: 'OpenCV', value: 'opencv_cpp' },
      { label: 'Eigen', value: 'eigen' },
      { label: 'wxWidgets', value: 'wxwidgets' },
      { label: 'C++ REST SDK', value: 'cpprestsdk' },
      { label: 'Protobuf', value: 'protobuf' },
      { label: 'gRPC', value: 'grpc' },
      { label: 'TBB', value: 'tbb' },
      { label: 'Cereal', value: 'cereal' },
      { label: 'spdlog', value: 'spdlog' },
      { label: 'fmt', value: 'fmt' },
    ]
  },
  {
    language: 'java',
    label: 'Java',
    frameworks: [
      { label: 'Spring', value: 'spring' },
      { label: 'JUnit', value: 'junit' },
      { label: 'Hibernate', value: 'hibernate' },
      { label: 'MyBatis', value: 'mybatis' },
      { label: 'Struts2', value: 'struts2' },
      { label: 'Log4j', value: 'log4j' },
      { label: 'SLF4J', value: 'slf4j' },
      { label: 'Apache Commons', value: 'apache_commons' },
      { label: 'Netty', value: 'netty' },
      { label: 'Dubbo', value: 'dubbo' },
      { label: 'Guava', value: 'guava' },
      { label: 'Jackson', value: 'jackson' },
      { label: 'Fastjson', value: 'fastjson' },
      { label: 'Lombok', value: 'lombok' },
    ]
  }
]

// 修改创建文件树节点的函数
const createTreeNode = (path, isFile = false) => {
  const name = path.split('/').pop()
  return {
    id: path,
    label: name,
    isFile,
    children: [],
    path,
    content: '',
    issues: [],
    errorCount: 0,
    warningCount: 0,
    showContent: false
  }
}

// 将路径转换为树结构
const pathToTree = (paths) => {
  console.log('Creating tree from paths:', paths)
  
  const root = {
    id: 'root',
    label: '项目根目录',
    children: [],
    path: ''
  }

  const validPaths = paths.filter(path => isValidFile({ name: path }))
  console.log('Valid paths:', validPaths)

  validPaths.forEach(path => {
    const normalizedPath = path.replace(/\\/g, '/')
    console.log('Processing path:', normalizedPath)
    
    const parts = normalizedPath.split('/').filter(Boolean)
    let current = root
    let currentPath = ''

    parts.forEach((part, index) => {
      currentPath += (currentPath ? '/' : '') + part
      const isFile = index === parts.length - 1
      
      let node = current.children.find(n => n.label === part)
      if (!node) {
        node = createTreeNode(currentPath, isFile)
        console.log('Created node:', { path: node.path, isFile: node.isFile, currentPath })
        
        const insertIndex = current.children.findIndex(child => {
          if (child.isFile === node.isFile) {
            return child.label.localeCompare(node.label) > 0
          }
          return child.isFile
        })
        
        if (insertIndex === -1) {
          current.children.push(node)
        } else {
          current.children.splice(insertIndex, 0, node)
        }
      }
      current = node
    })
  })

  const cleanEmptyFolders = (node) => {
    if (!node.children) return true
    
    node.children = node.children.filter(child => !cleanEmptyFolders(child))
    
    return !node.isFile && node.children.length === 0
  }

  root.children = root.children.filter(child => !cleanEmptyFolders(child))
  console.log('Final tree structure:', JSON.stringify(root.children, null, 2))

  return root.children
}

// 处理文件系统条目
const handleFileSystemEntries = async (items) => {
  const files = []
  const paths = []
  
  const processEntry = async (entry, parentPath = '') => {
    if (!entry) return

    if (entry instanceof File) {
      if (isValidFile(entry)) {
        console.log('Processing file:', entry.name)
        files.push(entry)
        paths.push(entry.name)
        entry.relativePath = entry.name
      }
      return
    }

    const currentPath = parentPath + (parentPath ? '/' : '') + entry.name
    
    if (entry.isFile) {
      const file = await new Promise((resolve) => entry.file(resolve))
      if (isValidFile(file)) {
        console.log('Processing file entry:', currentPath)
        file.relativePath = currentPath
        files.push(file)
        paths.push(currentPath)
        console.log('Added file with path:', currentPath)
      }
    } else if (entry.isDirectory) {
      console.log('Processing directory:', currentPath)
      const reader = entry.createReader()
      const entries = await new Promise((resolve) => {
        reader.readEntries((entries) => resolve(entries))
      })
      for (const entry of entries) {
        await processEntry(entry, currentPath)
      }
    }
  }

  for (const item of items) {
    const entry = item.webkitGetAsEntry && item.webkitGetAsEntry()
    if (entry) {
      await processEntry(entry)
    } else if (item.getAsFile) {
      const file = item.getAsFile()
      await processEntry(file)
    }
  }

  console.log('Processed files:', files.map(f => ({ name: f.name, relativePath: f.relativePath })))
  console.log('Processed paths:', paths)

  if (files.length === 0) {
    ElMessage.warning('没有找到支持的C/C++源代码文件')
    fileList.value = []
    fileTree.value = []
    return
  }

  handleFiles(files, paths)
}

// 验证文件类型 - 专门支持C/C++文件
const isValidFile = (file) => {
  const validExtensions = ['.c', '.cpp', '.cc', '.cxx', '.h', '.hpp', '.hxx']
  return validExtensions.some(ext => file.name.toLowerCase().endsWith(ext))
}

// 读取文件内容
const readFileContent = (file) => {
  return new Promise((resolve) => {
    const reader = new FileReader()
    reader.onload = (e) => resolve(e.target.result)
    reader.readAsText(file)
  })
}

// 更新文件树中的文件内容
const updateFileContent = async (files) => {
  console.log('Updating file contents for:', files.map(f => ({ 
    name: f.name, 
    relativePath: f.relativePath,
    webkitRelativePath: f.webkitRelativePath 
  })))
  // 清空旧内容
  fileContents.value.clear()
  
  for (const file of files) {
    const content = await readFileContent(file)
    const path = file.relativePath || file.webkitRelativePath || file.name
    const normalizedPath = path.replace(/\\/g, '/')
    console.log('Setting content for path:', normalizedPath, 'content length:', content.length)
    fileContents.value.set(normalizedPath, content)
  }

  const updateNode = (nodes) => {
    for (const node of nodes) {
      if (node.isFile) {
        const normalizedNodePath = node.path.replace(/\\/g, '/')
        console.log('Looking for content for node:', normalizedNodePath)
        console.log('Available paths in fileContents:', Array.from(fileContents.value.keys()))
        
        let content = fileContents.value.get(normalizedNodePath)
        if (!content) {
          const fileName = normalizedNodePath.split('/').pop()
          const matchingPath = Array.from(fileContents.value.keys()).find(path => {
            return path === normalizedNodePath || path.endsWith('/' + fileName)
          })
          if (matchingPath) {
            content = fileContents.value.get(matchingPath)
          }
        }
        
        if (content) {
          console.log('Found content for node:', normalizedNodePath)
          node.content = content
          console.log('Content updated, length:', node.content.length)
        } else {
          console.warn('No content found for path:', normalizedNodePath)
          console.warn('Node path:', normalizedNodePath)
          console.warn('Available paths:', Array.from(fileContents.value.keys()))
        }
      }
      if (node.children?.length > 0) {
        updateNode(node.children)
      }
    }
  }

  console.log('File contents map keys:', Array.from(fileContents.value.keys()))
  console.log('Current file tree paths:', fileTree.value.map(node => node.path))
  
  updateNode(fileTree.value)
}

// 处理文件
const handleFiles = async (files, paths = []) => {
  console.log('Handling files:', files.map(f => ({ 
    name: f.name, 
    relativePath: f.relativePath,
    webkitRelativePath: f.webkitRelativePath 
  })))
  console.log('With paths:', paths)
  
  const validFiles = files.filter(isValidFile)
  if (validFiles.length === 0) {
    ElMessage.warning('没有找到支持的C/C++源代码文件')
    fileList.value = []
    fileTree.value = []
    return
  }
  
  fileList.value = validFiles
  
  if (paths.length > 0) {
    const normalizedPaths = paths.map(path => path.replace(/\\/g, '/'))
    fileTree.value = pathToTree(normalizedPaths)
  } else {
    fileTree.value = validFiles.map(file => {
      const normalizedPath = file.name.replace(/\\/g, '/')
      const node = createTreeNode(normalizedPath, true)
      console.log('Created flat node:', { path: node.path, isFile: node.isFile })
      return node
    })
  }

  console.log('File tree created:', JSON.stringify(fileTree.value, null, 2))
  
  await updateFileContent(validFiles)
  
  // 项目名称已经有默认值，无需额外设置
  
  const validateFileContent = (nodes) => {
    nodes.forEach(node => {
      if (node.isFile) {
        console.log(`Validating file content: ${node.path}`, {
          hasContent: Boolean(node.content),
          contentLength: node.content?.length || 0,
          path: node.path
        })
      }
      if (node.children?.length > 0) {
        validateFileContent(node.children)
      }
    })
  }
  
  validateFileContent(fileTree.value)
}

// 文件选择
const handleSelectFiles = () => {
  const input = document.createElement('input')
  input.type = 'file'
  input.multiple = true
  input.accept = '.c,.cpp,.h,.hpp,.java'
  
  input.onchange = (e) => {
    const files = Array.from(e.target.files)
    if (files.length === 0) return
    
    const paths = files.map(file => file.name)
    handleFiles(files, paths)
  }
  
  input.click()
}

// 文件夹选择
const handleSelectFolder = () => {
  const input = document.createElement('input')
  input.type = 'file'
  input.webkitdirectory = true
  input.multiple = true
  input.accept = '.c,.cpp,.h,.hpp,.java'
  
  input.onchange = (e) => {
    const files = Array.from(e.target.files)
    if (files.length === 0) return
    
    const processedFiles = files.map(file => {
      file.relativePath = file.webkitRelativePath.replace(/\\/g, '/')
      return file
    })
    
    const paths = processedFiles.map(file => file.relativePath)
    console.log('Folder selection - files:', processedFiles.map(f => ({
      name: f.name,
      relativePath: f.relativePath,
      webkitRelativePath: f.webkitRelativePath
    })))
    
    handleFiles(processedFiles, paths)
  }
  
  input.click()
}

// 文件改变处理
const handleFileChange = (file, fileList) => {
  if (!isValidFile(file.raw)) {
    ElMessage.warning(`不支持的文件类型: ${file.name}`)
    const index = fileList.indexOf(file)
    if (index > -1) {
      fileList.splice(index, 1)
    }
  }
}

// 清空文件列表
const handleClear = () => {
  fileList.value = []
  fileTree.value = []
  analysisResult.value = null
  expandedFiles.value.clear()
  fileLineRanges.value.clear()  // 清空行号范围
  resetProjectName()  // 重置为新的时间戳项目名称
  if (uploadRef.value) {
    uploadRef.value.clearFiles()
  }
}

// 开始分析
const handleAnalyze = async () => {
  if (fileList.value.length === 0) {
    ElMessage.warning('请先选择要分析的文件')
    return
  }

  analyzing.value = true
  try {
    const codeFiles = []
    
    for (const file of fileList.value) {
      const content = await readFileContent(file)
      const language = getFileLanguage(file.name)
      const filePath = file.relativePath || file.name
      
      // 获取该文件的行号范围（如果有）
      const lineRange = fileLineRanges.value.get(filePath)
      
      codeFiles.push({
        fileName: file.name,
        filePath: filePath,
        content: content,
        language: language,
        lineRange: lineRange || null  // 添加行号范围
      })
    }
    
    const requestData = {
      files: codeFiles,
      frameworks: [],
      analysisOptions: {
        checkLevel: 'normal',
        includeWarnings: true,
        includeErrors: true
      },
      projectName: projectName.value.trim() || undefined,  // 添加项目名称，为空时传undefined
      timeLimit: timeLimit.value  // 添加时间限制参数
    }
    
    console.log('Sending request to backend:', requestData)
    
    // 准备请求头
    const headers = {
      'Content-Type': 'application/json',
    }
    
    // 如果用户已登录，添加认证头
    const token = localStorage.getItem('access_token')
    if (token) {
      headers['Authorization'] = `Bearer ${token}`
    }
    
    const response = await fetch('http://localhost:8000/api/analyze', {
      method: 'POST',
      headers: headers,
      body: JSON.stringify(requestData)
    })
    
    if (!response.ok) {
      const errorData = await response.json()
      throw new Error(errorData.error || `HTTP error! status: ${response.status}`)
    }
    
    const result = await response.json()
    console.log('Backend response:', result)
    
    if (!result.success) {
      throw new Error(result.error || '分析失败')
    }
    
    const fileResults = result.data.fileResults.map(fileResult => {
      const normalizedServerPath = (fileResult.filePath || '').replace(/\\/g, '/');
      const matchedFile = codeFiles.find(f => (f.filePath || f.fileName || '').replace(/\\/g, '/') === normalizedServerPath);
      return {
        filePath: fileResult.filePath,
        fileName: fileResult.fileName,
        fileContent: matchedFile ? matchedFile.content : '',
        issues: fileResult.issues,
        framework: fileResult.framework
      };
    })
    
    let totalIssues = 0
    
    fileResults.forEach(fileResult => {
      fileResult.issues.forEach(issue => {
        totalIssues++
      })
    })
    
    const processedResult = {
      summary: {
        totalFiles: result.data.summary.totalFiles,
        totalIssues: totalIssues,
        analysisTime: result.data.summary.analysisTime,
        defectSummary: result.data.summary.defectSummary || null
      },
      fileResults: fileResults
    }
    
    analysisResult.value = processedResult
    
    await updateFileContent(fileList.value)

    expandedFiles.value.clear()
    processedResult.fileResults.forEach(fileResult => {
      if (fileResult.issues && fileResult.issues.length > 0) {
        const normalizedPath = fileResult.filePath.replace(/\\/g, '/')
        expandedFiles.value.add(normalizedPath)
      }
    })

    ElMessage.success(`分析完成：发现 ${totalIssues} 个缺陷`)
    
    // 分析完成后自动跳转到缺陷展示页面
    setTimeout(() => {
      globalState.value.activeMenuItem = 'defect-display'
      // 刷新历史记录以标记新增的记录
      if (globalState.value.isLoggedIn) {
        fetchAnalysisHistory().then(() => {
          // 自动选择最新的历史记录
          if (defectDisplayState.value.analysisHistory.length > 0) {
            defectDisplayState.value.selectedHistoryId = defectDisplayState.value.analysisHistory[0].id
          }
        })
      }
      ElMessage.info('已自动跳转到缺陷展示页面')
    }, 2000)
    
  } catch (error) {
    console.error('Analysis failed:', error)
    ElMessage.error('分析失败：' + error.message)
  } finally {
    analyzing.value = false
  }
}

// 导出报告
const handleExport = () => {
  const report = JSON.stringify(analysisResult.value, null, 2)
  const blob = new Blob([report], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = 'analysis-report.json'
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}

// 显示建议
const showSuggestion = (issue) => {
  selectedIssue.value = issue
  dialogVisible.value = true
}

// 获取问题类型对应的标签类型
const getIssueType = (severity) => {
  const types = {
    error: 'danger',
    warning: 'warning'
  }
  return types[severity] || 'warning'
}

// 处理拖放
const handleDrop = (e) => {
  e.preventDefault()
  isDragover.value = false
  const items = e.dataTransfer.items
  handleFileSystemEntries(Array.from(items))
}

// 处理拖放进入
const handleDragOver = (e) => {
  e.preventDefault()
  e.stopPropagation()
  isDragover.value = true
  if (e.dataTransfer) {
    e.dataTransfer.dropEffect = 'copy'
  }
}

// 处理拖放离开
const handleDragLeave = (e) => {
  e.preventDefault()
  e.stopPropagation()
  isDragover.value = false
}

// 计算属性：过滤出有内容的文件节点
const fileNodes = computed(() => {
  return fileTree.value.filter(node => node.isFile && node.content)
})

// 判断是否为单文件上传（非文件夹上传）
const isSingleFileMode = computed(() => {
  // 如果文件列表中所有文件都没有relativePath或webkitRelativePath，则为单文件模式
  if (fileList.value.length === 0) return false
  return fileList.value.every(file => !file.relativePath && !file.webkitRelativePath)
})

// 设置文件的行号范围
const setFileLineRange = (filePath, start, end) => {
  if (start || end) {
    fileLineRanges.value.set(filePath, { start: start || null, end: end || null })
  } else {
    fileLineRanges.value.delete(filePath)
  }
}

// 获取文件的行号范围
const getFileLineRange = (filePath) => {
  return fileLineRanges.value.get(filePath) || { start: null, end: null }
}

// 添加新的计算属性：构建问题的树形结构
const issuesTree = computed(() => {
  const analysisData = currentAnalysisResult.value
  if (!analysisData) return []
  
  const root = {
    id: 'root',
    label: '项目根目录',
    children: [],
    path: ''
  }

  analysisData.fileResults.forEach(fileResult => {
    const normalizedPath = fileResult.filePath.replace(/\\/g, '/')
    const parts = normalizedPath.split('/').filter(Boolean)
    let current = root
    let currentPath = ''

    parts.forEach((part, index) => {
      currentPath += (currentPath ? '/' : '') + part
      const isFile = index === parts.length - 1
      
      let node = current.children.find(n => n.label === part)
      if (!node) {
        // 如果是文件节点，尝试从fileContents中获取内容
        let content = null
        if (isFile) {
          content = fileContents.value.get(normalizedPath)
          if (!content) {
            // 尝试通过文件名匹配
            const fileName = normalizedPath.split('/').pop()
            const matchingPath = Array.from(fileContents.value.keys()).find(path => {
              return path === normalizedPath || path.endsWith('/' + fileName)
            })
            if (matchingPath) {
              content = fileContents.value.get(matchingPath)
              console.log(`Found content for ${normalizedPath} via matching path: ${matchingPath}`)
            }
          } else {
            console.log(`Found content for ${normalizedPath} directly`)
          }
          
          if (!content) {
            console.warn(`No content found for file: ${normalizedPath}, available keys:`, Array.from(fileContents.value.keys()))
          }
        }
        
        node = {
          id: currentPath,
          label: part,
          isFile,
          children: [],
          path: currentPath,
          issues: isFile ? fileResult.issues : [],
          fileName: isFile ? fileResult.fileName : null,
          content: content,  // 使用content字段而不是fileContent
          lineRange: isFile ? fileResult.lineRange : null  // 添加行号范围信息
        }
        
        const insertIndex = current.children.findIndex(child => {
          if (child.isFile === node.isFile) {
            return child.label.localeCompare(node.label) > 0
          }
          return child.isFile
        })
        
        if (insertIndex === -1) {
          current.children.push(node)
        } else {
          current.children.splice(insertIndex, 0, node)
        }
      }
      current = node
    })
  })

  const calculateIssueCounts = (node) => {
    let totalIssues = 0

    if (node.issues) {
      totalIssues = node.issues.length
    }

    if (node.children) {
      node.children.forEach(child => {
        const counts = calculateIssueCounts(child)
        totalIssues += counts.totalIssues
      })
    }

    // 为了兼容现有显示逻辑，将总数分配给errorCount和warningCount
    node.errorCount = totalIssues
    node.warningCount = 0
    return { totalIssues, errorCount: totalIssues, warningCount: 0 }
  }

  calculateIssueCounts(root)
  return root.children
})

// 获取缺陷类型名称
const getDefectTypeName = (defectType) => {
  const typeNames = {
    'UNINIT': '未初始化',
    'HEAPOOB': '堆越界',
    'CONCROOB': '数组越界',
    'USERINPUT': '输入污点',
    'UAF': '释放后使用'
  }
  return typeNames[defectType] || '缺陷'
}

// 获取指定行号的代码上下文（前后各3行）
const getCodeContext = (fileNode, lineNumber, contextLines = 3) => {
  console.log('getCodeContext called:', { 
    hasNode: !!fileNode, 
    hasContent: !!fileNode?.content, 
    contentLength: fileNode?.content?.length,
    lineNumber,
    nodePath: fileNode?.path
  })
  
  if (!fileNode || !fileNode.content) {
    console.warn('No fileNode or content available for context')
    return null
  }
  
  const lines = fileNode.content.split('\n')
  const targetLine = lineNumber - 1 // 转换为0索引
  
  if (targetLine < 0 || targetLine >= lines.length) {
    console.warn('Line number out of range:', { targetLine, totalLines: lines.length })
    return null
  }
  
  const startLine = Math.max(0, targetLine - contextLines)
  const endLine = Math.min(lines.length - 1, targetLine + contextLines)
  
  const contextLines_data = []
  for (let i = startLine; i <= endLine; i++) {
    contextLines_data.push({
      number: i + 1,
      content: lines[i],
      isErrorLine: i === targetLine
    })
  }
  
  console.log('Returning context lines:', contextLines_data.length)
  return contextLines_data
}

// 根据文件路径查找文件节点
const findFileNodeByPath = (nodes, filePath) => {
  for (const node of nodes) {
    if (node.isFile && node.path === filePath) {
      return node
    }
    if (node.children) {
      const found = findFileNodeByPath(node.children, filePath)
      if (found) return found
    }
  }
  return null
}

// 获取缺陷类型标签类型
const getDefectTagType = (defectType) => {
  const tagTypes = {
    'UNINIT': 'danger',
    'HEAPOOB': 'danger', 
    'CONCROOB': 'warning',
    'USERINPUT': 'warning',
    'UAF': 'danger'
  }
  return tagTypes[defectType] || 'info'
}

// 计算属性：默认展开的树节点键
const defaultExpandedKeys = computed(() => {
  if (!analysisResult.value) return []
  
  const expandedKeys = []
  const collectFolderKeys = (nodes) => {
    nodes.forEach(node => {
      if (!node.isFile) {
        expandedKeys.push(node.id)
        if (node.children && node.children.length > 0) {
          collectFolderKeys(node.children)
        }
      }
    })
  }
  
  collectFolderKeys(issuesTree.value)
  return expandedKeys
})

// 切换文件展开状态
const toggleFileExpand = (fileId) => {
  if (expandedFiles.value.has(fileId)) {
    expandedFiles.value.delete(fileId)
  } else {
    expandedFiles.value.add(fileId)
  }
}

// 检查文件是否展开
const isFileExpanded = (fileId) => {
  return expandedFiles.value.has(fileId)
}

// 展开所有文件
const expandAllFiles = () => {
  const analysisData = currentAnalysisResult.value
  if (!analysisData) return
  
  const collectFileIds = (nodes) => {
    nodes.forEach(node => {
      if (node.isFile && node.issues && node.issues.length > 0) {
        expandedFiles.value.add(node.id)
      }
      if (node.children && node.children.length > 0) {
        collectFileIds(node.children)
      }
    })
  }
  
  collectFileIds(issuesTree.value)
}

// 折叠所有文件
const collapseAllFiles = () => {
  expandedFiles.value.clear()
}

// 添加代码高亮处理函数
const highlightCode = (code, language) => {
  if (!code) return ''
  try {
    if (language) {
      return hljs.highlight(code, { language }).value
    }
    return hljs.highlightAuto(code).value
  } catch (e) {
    return code
  }
}

// 获取文件的语言类型
const getFileLanguage = (filename) => {
  const ext = filename.split('.').pop().toLowerCase()
  const languageMap = {
    'c': 'c',
    'cpp': 'cpp',
    'cxx': 'cpp',
    'cc': 'cpp',
    'h': 'c',
    'hpp': 'cpp',
    'hxx': 'cpp',
    'java': 'java'
  }
  return languageMap[ext] || 'c'
}

// 获取文件的框架信息
const getFileFramework = (filePath) => {
  const analysisData = currentAnalysisResult.value
  if (!analysisData) return null
  const fileResult = analysisData.fileResults.find(f => f.filePath === filePath)
  return fileResult && fileResult.framework !== 'unknown' ? fileResult.framework : null
}

// 修改 getCodeLines 函数
const getCodeLines = (content, language) => {
  const highlightedCode = highlightCode(content, language)
  return highlightedCode.split('\n').map((line, index) => ({
    number: index + 1,
    content: line
  }))
}

// 获取上下文代码行
const getContextLines = (content, lineNumber) => {
  const lines = content.split('\n');
  const startLine = Math.max(1, lineNumber - 5);
  const endLine = Math.min(lines.length, lineNumber + 5);
  const contextLines = [];

  for (let i = startLine; i <= endLine; i++) {
    contextLines.push({
      number: i,
      content: lines[i - 1],
      isTarget: i === lineNumber
    });
  }
  return contextLines;
};

// 检查登录状态并自动登录
const checkLoginStatus = async () => {
  const token = localStorage.getItem('access_token')
  
  if (!token) {
    return false
  }

  try {
    // 验证token有效性
    const response = await fetch('http://localhost:8000/api/auth/me', {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json',
      }
    })

    if (response.ok) {
      const userInfo = await response.json()
      
      // 恢复用户状态
      globalState.value.currentUser = userInfo
      globalState.value.isLoggedIn = true
      globalState.value.userRole = userInfo.role
      
      console.log('自动登录成功:', userInfo.username)
      return true
    } else {
      // token无效，清理本地存储
      localStorage.removeItem('access_token')
      localStorage.removeItem('token_type')
      return false
    }
  } catch (error) {
    console.error('检查登录状态失败:', error)
    // 网络错误时清理token
    localStorage.removeItem('access_token')
    localStorage.removeItem('token_type')
    return false
  }
}

// 页面加载时检查登录状态
onMounted(async () => {
  await checkLoginStatus()
})

// ========== 缺陷展示页面相关方法 ==========

// 计算属性：获取问题分类统计
const getCategoryStats = computed(() => {
  const analysisData = currentAnalysisResult.value
  if (!analysisData) return {}
  
  const stats = {}
  analysisData.fileResults.forEach(fileResult => {
    fileResult.issues.forEach(issue => {
      const category = issue.category || 'general'
      stats[category] = (stats[category] || 0) + 1
    })
  })
  return stats
})

// 计算属性：获取缺陷类型统计
const getDefectTypeStats = computed(() => {
  const analysisData = currentAnalysisResult.value
  if (!analysisData || !analysisData.summary.defectSummary) return {}
  
  const defectSummary = analysisData.summary.defectSummary
  return {
    uninit: defectSummary.uninitCount || 0,
    heapoob: defectSummary.heapoobCount || 0,
    concroob: defectSummary.concroobCount || 0,
    userinput: defectSummary.userinputCount || 0,
    uaf: defectSummary.uafCount || 0
  }
})

// 获取分类颜色
const getCategoryColor = (category) => {
  const colors = {
    'framework': '#22c55e',
    'style': '#3b82f6', 
    'performance': '#f59e0b',
    'security': '#ef4444',
    'general': '#6b7280'
  }
  return colors[category] || colors.general
}



// ========== 分析历史管理方法 ==========

// 获取分析历史列表
const fetchAnalysisHistory = async () => {
  if (!globalState.value.isLoggedIn) {
    return Promise.resolve()
  }

  defectDisplayState.value.loadingHistory = true
  try {
    const token = localStorage.getItem('access_token')
    const response = await fetch('http://localhost:8000/api/analysis-history?limit=20', {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json',
      }
    })

    const result = await response.json()
    if (result.success) {
      defectDisplayState.value.analysisHistory = result.data
    } else {
      console.error('获取分析历史失败:', result.error)
    }
  } catch (error) {
    console.error('获取分析历史失败:', error)
  } finally {
    defectDisplayState.value.loadingHistory = false
  }
}

// 获取当前分析的项目名称
const getCurrentAnalysisProjectName = () => {
  return projectName.value || '未命名项目'
}

// 加载历史记录到当前分析
const loadHistoryToCurrentAnalysis = async (historyId) => {
  if (!globalState.value.isLoggedIn) {
    return
  }

  try {
    const token = localStorage.getItem('access_token')
    const response = await fetch(`http://localhost:8000/api/analysis-history/${historyId}`, {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json',
      }
    })

    const result = await response.json()
    if (result.success && result.data.analysis_result) {
      // 将历史数据加载到当前分析
      analysisResult.value = result.data.analysis_result
      
      // 从历史记录中提取文件内容并填充到fileContents
      fileContents.value.clear()
      if (result.data.analysis_result.fileResults) {
        result.data.analysis_result.fileResults.forEach(fileResult => {
          if (fileResult.content) {
            const normalizedPath = fileResult.filePath.replace(/\\/g, '/')
            fileContents.value.set(normalizedPath, fileResult.content)
            console.log(`Loaded content for history file: ${normalizedPath}, length: ${fileResult.content.length}`)
          }
        })
      }
      console.log(`Total files loaded from history: ${fileContents.value.size}`)
      
      // 更新项目名称为历史记录的名称
      projectName.value = result.data.project_name
      
      // 标记选中的历史记录
      defectDisplayState.value.selectedHistoryId = historyId
      
      // 不自动跳转，让用户自己决定何时切换到当前分析页面
      ElMessage.success(`已加载历史分析：${result.data.project_name}`)
    } else {
      ElMessage.error('无法加载历史分析详情')
    }
  } catch (error) {
    console.error('获取历史分析详情失败:', error)
    ElMessage.error('获取历史分析详情失败')
  }
}

// 切换显示视图
const switchDefectView = (view) => {
  defectDisplayState.value.currentView = view
  if (view === 'history' && defectDisplayState.value.analysisHistory.length === 0) {
    fetchAnalysisHistory()
  }
}

// 显示删除确认对话框
const showDeleteConfirm = (historyId, projectName, event) => {
  // 阻止事件冒泡，避免触发历史记录点击事件
  event?.stopPropagation()
  
  defectDisplayState.value.deletingHistoryId = historyId
  defectDisplayState.value.deletingProjectName = projectName
  defectDisplayState.value.showDeleteDialog = true
}

// 删除历史记录
const deleteHistory = async () => {
  if (!globalState.value.isLoggedIn || !defectDisplayState.value.deletingHistoryId) {
    return
  }

  try {
    const token = localStorage.getItem('access_token')
    const response = await fetch(`http://localhost:8000/api/analysis-history/${defectDisplayState.value.deletingHistoryId}`, {
      method: 'DELETE',
      headers: {
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json',
      }
    })

    const result = await response.json()
    if (result.success) {
      ElMessage.success('分析历史已删除')
      
      // 如果删除的是当前选中的记录，清空选中状态和分析结果
      if (defectDisplayState.value.selectedHistoryId === defectDisplayState.value.deletingHistoryId) {
        defectDisplayState.value.selectedHistoryId = null
        analysisResult.value = null
        projectName.value = generateDefaultProjectName()
      }
      
      // 刷新历史记录列表
      await fetchAnalysisHistory()
      
    } else {
      ElMessage.error('删除失败：' + (result.message || '未知错误'))
    }
  } catch (error) {
    console.error('删除历史记录失败:', error)
    ElMessage.error('删除失败，请稍后重试')
  } finally {
    // 关闭对话框并清理状态
    defectDisplayState.value.showDeleteDialog = false
    defectDisplayState.value.deletingHistoryId = null
    defectDisplayState.value.deletingProjectName = ''
  }
}

// 取消删除
const cancelDelete = () => {
  defectDisplayState.value.showDeleteDialog = false
  defectDisplayState.value.deletingHistoryId = null
  defectDisplayState.value.deletingProjectName = ''
}

// 计算属性：当前显示的分析结果
const currentAnalysisResult = computed(() => {
  return analysisResult.value
})

// 格式化时间显示（后端已返回北京时间）
const formatDateTime = (dateStr) => {
  if (!dateStr) return ''
  const date = new Date(dateStr)
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit'
  })
}

// ========== 项目名称初始化 ==========


const resetProjectName = () => {
  projectName.value = generateDefaultProjectName()
}


</script>

<template>
  <div class="app-container">
    <el-container class="main-container">
      <!-- 顶部导航栏 -->
      <el-header class="modern-header" height="auto">
        <!-- Logo和品牌区 -->
        <div class="header-top">
          <div class="brand-area">
            <div class="logo-wrapper">
              <svg class="logo-icon" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M12 2L2 7L12 12L22 7L12 2Z" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                <path d="M2 17L12 22L22 17" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                <path d="M2 12L12 17L22 12" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
              </svg>
              <div class="brand-text">
                <h1 class="brand-title">CodeGuard</h1>
                <span class="brand-subtitle">代码安全检测平台</span>
          </div>
            </div>
          </div>
          
          <!-- 用户区域 -->
          <div class="user-area">
            <div v-if="globalState.isLoggedIn" class="user-profile">
              <el-dropdown trigger="click" @command="handleUserCommand">
                <div class="user-badge">
                  <el-avatar :size="36" class="user-avatar">
                  <el-icon><User /></el-icon>
                  </el-avatar>
                  <div class="user-info-text">
                    <span class="username">{{ globalState.currentUser.username }}</span>
                    <span class="user-role">{{ globalState.userRole === 'admin' ? '管理员' : '用户' }}</span>
            </div>
                  <el-icon class="dropdown-arrow"><ArrowDown /></el-icon>
            </div>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item command="changePassword">
                      <el-icon><Lock /></el-icon>
                      <span>修改密码</span>
                    </el-dropdown-item>
                    <el-dropdown-item command="logout" divided>
                      <el-icon><SwitchButton /></el-icon>
                      <span>退出登录</span>
                    </el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
          </div>
            <div v-else class="auth-actions">
              <el-button class="auth-btn" @click="authState.showLoginDialog = true">
                <el-icon><User /></el-icon>
                登录
              </el-button>
              <el-button type="primary" class="auth-btn primary" @click="authState.showRegisterDialog = true">
                <el-icon><UserFilled /></el-icon>
                注册
              </el-button>
        </div>
          </div>
        </div>

        <!-- 横向导航菜单 -->
        <div class="nav-bar">
          <el-menu
            :default-active="globalState.activeMenuItem"
            mode="horizontal"
            class="horizontal-menu"
            @select="switchMenu"
          >
            <el-menu-item 
              v-for="item in menuItems" 
              :key="item.id" 
              :index="item.id"
              :disabled="!canAccessMenu(item)"
              class="nav-menu-item"
            >
              <div class="menu-item-content">
                <el-icon class="menu-icon"><component :is="item.icon" /></el-icon>
                <span class="menu-label">{{ item.label }}</span>
                <el-badge 
                v-if="item.requireAuth && !globalState.isLoggedIn" 
                  value="登录"
                type="warning"
                  class="menu-badge"
                />
                <el-badge 
                v-if="item.requireRole && globalState.userRole !== item.requireRole" 
                  value="管理员"
                type="danger"
                  class="menu-badge"
                />
              </div>
            </el-menu-item>
          </el-menu>
        </div>
      </el-header>

        <!-- 主内容区域 -->
      <el-main class="modern-main">
          <!-- 项目管理（原代码分析功能） -->
          <div v-if="globalState.activeMenuItem === 'project-analysis'" class="content-section">
            <!-- ... 保留原有的所有代码分析功能内容 ... -->
            <!-- 支持的缺陷检测类型 -->
            <el-card class="framework-card">
              <template #header>
                <div class="card-header">
                  <span>支持的缺陷检测类型</span>
                  <el-tag type="success" size="small">5种类型</el-tag>
                </div>
              </template>
              
              <div class="framework-info">
                <p>系统将自动检测C/C++代码中的以下5种安全漏洞：</p>
                <div class="defect-types-preview">
                  <div 
                    v-for="(defectType, key) in defectTypes" 
                    :key="key"
                    class="defect-type-preview"
                    :class="defectType.severity"
                  >
                    <div class="defect-type-preview-icon">{{ defectType.icon }}</div>
                    <div class="defect-type-preview-info">
                      <div class="defect-type-preview-name">{{ defectType.name }}</div>
                      <div class="defect-type-preview-desc">{{ defectType.description }}</div>
                    </div>
                  </div>
                </div>
              </div>
            </el-card>
            
            <el-card class="upload-card">
              <template #header>
                <div class="card-header">
                  <span>项目上传</span>
                  <el-button type="primary" @click="handleClear" :disabled="!fileList.length">
                    清空
                  </el-button>
                </div>
              </template>

              <div 
                class="upload-area" 
                @drop.prevent="handleDrop" 
                @dragover.prevent="handleDragOver"
                @dragleave.prevent="handleDragLeave"
                :class="{ 'is-dragover': isDragover }"
              >
                <div class="upload-trigger" v-if="!fileTree.length">
                  <el-icon class="upload-icon"><Upload /></el-icon>
                  <div class="upload-text">
                    <p>将文件或文件夹拖到此处，或</p>
                    <div class="upload-buttons">
                      <el-button type="primary" @click.stop="handleSelectFolder">
                        选择文件夹
                      </el-button>
                      <el-button type="primary" @click.stop="handleSelectFiles">
                        选择文件
                      </el-button>
                    </div>
                  </div>
                </div>

                <!-- 文件树展示 -->
                <div v-if="fileTree.length && fileList.length" class="file-tree-section">
                  <h3>项目结构：</h3>
                  <el-tree
                    :data="fileTree"
                    :props="{ children: 'children', label: 'label' }"
                    node-key="id"
                    default-expand-all
                    class="file-tree"
                  >
                    <template #default="{ node, data }">
                      <div class="tree-node-content">
                        <div class="node-header" @click="data.isFile && (data.showContent = !data.showContent)">
                          <span class="custom-tree-node">
                            <el-icon class="tree-icon" :class="{ 'folder-icon': !data.isFile, 'file-icon': data.isFile }">
                              <Folder v-if="!data.isFile" />
                              <Document v-else />
                            </el-icon>
                            <span :class="{ 'is-file': data.isFile, 'is-folder': !data.isFile }">{{ node.label }}</span>
                            <span v-if="data.isFile && (data.errorCount || data.warningCount)" class="issue-count">
                              <el-tag v-if="data.errorCount" type="danger" size="small" class="count-tag">
                                {{ data.errorCount }} 错误
                              </el-tag>
                              <el-tag v-if="data.warningCount" type="warning" size="small" class="count-tag">
                                {{ data.warningCount }} 警告
                              </el-tag>
                            </span>
                          </span>
                        </div>
                        
                        <!-- 文件内容展示 -->
                        <div v-if="data.isFile && data.showContent" class="file-content">
                          <div class="code-header">
                            <span class="file-language">{{ getFileLanguage(data.label).toUpperCase() }}</span>
                            <span class="file-size">{{ (data.content.length / 1024).toFixed(1) }} KB</span>
                          </div>
                          <div class="code-container">
                            <div class="code-block">
                              <div v-for="line in getCodeLines(data.content, getFileLanguage(data.label))" 
                                   :key="line.number" 
                                   class="code-line"
                                   :class="{ 'has-issue': data.issues?.some(issue => issue.line === line.number) }">
                                <span class="line-number">{{ line.number.toString().padStart(3, ' ') }}</span>
                                <span class="line-content" v-html="line.content"></span>
                              </div>
                            </div>
                            <div 
                              v-for="issue in data.issues" 
                              :key="issue.line"
                              class="issue-marker"
                              :class="issue.severity"
                              :style="{ top: `${(issue.line - 1) * 24 + 40}px` }"
                            >
                              <el-tooltip 
                                :content="issue.description"
                                placement="right"
                                :effect="issue.severity === 'error' ? 'light' : 'dark'"
                              >
                                <el-icon><Warning /></el-icon>
                              </el-tooltip>
                            </div>
                          </div>
                        </div>
                      </div>
                    </template>
                  </el-tree>
                  <div class="file-count">
                    <p>共 {{ fileList.length }} 个源代码文件</p>
                  </div>
                </div>

                <div v-if="fileList.length" class="file-stats">
                  <!-- 项目名称设置 -->
                  <div class="project-name-section">
                    <el-input
                      v-model="projectName"
                      placeholder="请输入项目名称"
                      clearable
                      maxlength="50"
                      show-word-limit
                      size="large"
                    >
                      <template #prepend>
                        <el-icon><DocumentCopy /></el-icon>
                        项目名称
                      </template>
                    </el-input>
                  </div>

                  <!-- 时间限制设置 -->
                  <div class="time-limit-section">
                    <el-input-number
                      v-model="timeLimit"
                      :min="30"
                      :max="600"
                      :step="30"
                      size="large"
                      controls-position="right"
                      style="width: 100%"
                    >
                      <template #prepend>
                        <el-icon><Timer /></el-icon>
                        时间限制 (秒)
                      </template>
                    </el-input-number>
                    <div class="time-limit-hint">
                      <el-text type="info" size="small">
                        分析超时时间，建议30-600秒之间，默认120秒
                      </el-text>
                    </div>
                  </div>

                  <!-- 行号范围设置（仅单文件模式显示） -->
                  <div v-if="isSingleFileMode && fileList.length === 1" class="line-range-section">
                    <el-card shadow="never" class="line-range-card">
                      <template #header>
                        <div class="line-range-header">
                          <el-icon><Aim /></el-icon>
                          <span>行号过滤（可选）</span>
                        </div>
                      </template>
                      <div class="line-range-inputs">
                        <el-input-number
                          v-model="getFileLineRange(fileList[0].name).start"
                          :min="1"
                          placeholder="起始行"
                          controls-position="right"
                          size="default"
                          @change="(val) => setFileLineRange(fileList[0].name, val, getFileLineRange(fileList[0].name).end)"
                        >
                          <template #prefix>起始行</template>
                        </el-input-number>
                        <span class="line-range-separator">~</span>
                        <el-input-number
                          v-model="getFileLineRange(fileList[0].name).end"
                          :min="getFileLineRange(fileList[0].name).start || 1"
                          placeholder="结束行"
                          controls-position="right"
                          size="default"
                          @change="(val) => setFileLineRange(fileList[0].name, getFileLineRange(fileList[0].name).start, val)"
                        >
                          <template #prefix>结束行</template>
                        </el-input-number>
                      </div>
                      <div class="line-range-hint">
                        <el-text type="info" size="small">
                          留空表示分析整个文件。例如：10~50 表示只分析第10行到第50行
                        </el-text>
                      </div>
                    </el-card>
                  </div>

                  <el-button type="success" @click="handleAnalyze" :loading="analyzing" size="large">
                    <el-icon><DataAnalysis /></el-icon>
                    开始分析
                  </el-button>
                </div>
              </div>
            </el-card>


          </div>

          <!-- 缺陷展示 -->
          <div v-else-if="globalState.activeMenuItem === 'defect-display'" class="content-section">
            
            <!-- 视图切换和历史记录功能（仅登录用户可见） -->
            <el-card v-if="globalState.isLoggedIn" class="defect-view-selector-card">
              <template #header>
                <div class="card-header">
                  <span>缺陷分析</span>
                  <el-segmented 
                    v-model="defectDisplayState.currentView" 
                    :options="[
                      { label: '当前分析', value: 'current' },
                      { label: '历史记录', value: 'history' }
                    ]"
                    @change="switchDefectView"
                  />
                </div>
              </template>

              <!-- 历史记录列表 -->
              <div v-if="defectDisplayState.currentView === 'history'" class="history-section">
                <div v-loading="defectDisplayState.loadingHistory" class="history-loading-wrapper">
                  <div v-if="defectDisplayState.analysisHistory.length === 0 && !defectDisplayState.loadingHistory" class="no-history">
                    <el-empty description="暂无分析历史记录">
                      <el-button type="primary" @click="globalState.activeMenuItem = 'project-analysis'">
                        去新增项目页面开始分析
                      </el-button>
                    </el-empty>
                  </div>

                  <div v-else class="history-list">
                    <div 
                      v-for="history in defectDisplayState.analysisHistory" 
                      :key="history.id"
                      class="history-item"
                      :class="{ 'active': defectDisplayState.selectedHistoryId === history.id }"
                      @click="loadHistoryToCurrentAnalysis(history.id)"
                    >
                      <div class="history-header">
                        <div class="history-title">
                          <el-icon><Document /></el-icon>
                          <span class="project-name">{{ history.project_name }}</span>
                          <el-tag v-if="defectDisplayState.selectedHistoryId === history.id" type="success" size="small">
                            当前查看
                          </el-tag>
                        </div>
                        <div class="history-actions">
                          <div class="history-date">{{ formatDateTime(history.created_at) }}</div>
                          <el-button 
                            type="danger" 
                            size="small" 
                            :icon="CircleClose"
                            circle
                            class="delete-btn"
                            @click="showDeleteConfirm(history.id, history.project_name, $event)"
                            title="删除此分析记录"
                          />
                        </div>
                      </div>
                      
                      <div class="history-stats">
                        <div class="stat-item">
                          <el-icon><Files /></el-icon>
                          <span>{{ history.file_count }} 文件</span>
                        </div>
                        <div class="stat-item">
                          <el-icon><Search /></el-icon>
                          <span>{{ history.total_issues }} 问题</span>
                        </div>
                        <div class="stat-item error" v-if="history.error_count > 0">
                          <el-icon><CircleClose /></el-icon>
                          <span>{{ history.error_count }} 错误</span>
                        </div>
                        <div class="stat-item warning" v-if="history.warning_count > 0">
                          <el-icon><WarnTriangleFilled /></el-icon>
                          <span>{{ history.warning_count }} 警告</span>
                        </div>
                      </div>

                      <div v-if="history.frameworks_detected && history.frameworks_detected.length > 0" class="history-frameworks">
                        <el-tag 
                          v-for="framework in history.frameworks_detected" 
                          :key="framework"
                          size="small"
                          class="framework-tag"
                        >
                          {{ framework }}
                        </el-tag>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </el-card>
            
            <!-- 如果有分析结果，显示缺陷详情 -->
            <div v-if="currentAnalysisResult && currentAnalysisResult.summary" class="defect-display">
              <!-- 缺陷概览卡片 -->
              <el-card class="defect-overview-card">
                <template #header>
                  <div class="card-header">
                    <div class="defect-title">
                      <span class="defect-main-title">缺陷概览</span>
                      <span class="project-name-display">{{ getCurrentAnalysisProjectName() }}</span>
                    </div>
                    <div>
                      <el-button type="success" size="small" @click="handleExport" style="margin-right: 8px;">
                        导出报告
                      </el-button>
                      <el-button type="primary" size="small" @click="globalState.activeMenuItem = 'project-analysis'">
                        返回项目管理
                      </el-button>
                    </div>
                  </div>
                </template>
                <div class="defect-summary">
                  <el-row :gutter="20">
                    <el-col :span="6">
                      <div class="summary-item total">
                        <div class="summary-icon">
                          <el-icon><Files /></el-icon>
                        </div>
                        <div class="summary-content">
                          <div class="summary-value">{{ currentAnalysisResult.summary.totalFiles }}</div>
                          <div class="summary-label">分析文件数</div>
                        </div>
                      </div>
                    </el-col>
                    <el-col :span="6">
                      <div class="summary-item issues">
                        <div class="summary-icon">
                          <el-icon><Search /></el-icon>
                        </div>
                        <div class="summary-content">
                          <div class="summary-value">{{ currentAnalysisResult.summary.totalIssues }}</div>
                          <div class="summary-label">发现问题数</div>
                        </div>
                      </div>
                    </el-col>
                    <el-col :span="12">
                      <div class="summary-item defect">
                        <div class="summary-icon">
                          <el-icon><Warning /></el-icon>
                        </div>
                        <div class="summary-content">
                          <div class="summary-value">{{ currentAnalysisResult.summary.totalIssues }}</div>
                          <div class="summary-label">缺陷</div>
                        </div>
                      </div>
                    </el-col>
                  </el-row>
                </div>
                
                <!-- 检测到的框架部分已移除 -->
                
                <!-- 5种缺陷类型统计 -->
                <div class="defect-types-overview">
                  <h4><el-icon style="margin-right: 8px;"><DataAnalysis /></el-icon>缺陷类型统计</h4>
                  <div class="defect-types-grid">
                    <div 
                      v-for="(defectType, key) in defectTypes" 
                      :key="key"
                      class="defect-type-card"
                      :class="defectType.severity"
                    >
                      <div class="defect-type-icon">{{ defectType.icon }}</div>
                      <div class="defect-type-info">
                        <div class="defect-type-name">{{ defectType.name }}</div>
                        <div class="defect-type-count">{{ getDefectTypeStats[key] || 0 }} 个</div>
                        <div class="defect-type-description">{{ defectType.description }}</div>
                      </div>
                    </div>
                  </div>
                </div>
              </el-card>

              <!-- 问题分类统计部分已移除 -->

              <!-- 问题详情列表 - 树形展示 -->
              <el-card class="defect-detail-card">
                <template #header>
                  <div class="card-header">
                    <span>代码问题详情</span>
                    <div class="issues-controls">
                      <el-button size="small" @click="expandAllFiles">展开所有文件</el-button>
                      <el-button size="small" @click="collapseAllFiles">折叠所有文件</el-button>
                    </div>
                  </div>
                </template>
                
                <el-tree
                  :data="issuesTree"
                  :props="{ children: 'children', label: 'label' }"
                  node-key="id"
                  :default-expanded-keys="defaultExpandedKeys"
                  class="issues-tree"
                >
                <template #default="{ node, data }">
                  <div class="tree-node-content">
                    <div 
                      class="node-header" 
                      :class="{ 'clickable': data.isFile && data.issues.length > 0 }"
                      @click="data.isFile && data.issues.length > 0 && toggleFileExpand(data.id)"
                    >
                      <span class="custom-tree-node">
                        <el-icon 
                          class="tree-icon" 
                          :class="{ 
                            'folder-icon': !data.isFile, 
                            'file-icon': data.isFile,
                            'expand-icon': data.isFile && data.issues.length > 0
                          }"
                        >
                          <Folder v-if="!data.isFile" />
                          <template v-else-if="data.isFile && data.issues.length > 0">
                            <el-icon v-if="isFileExpanded(data.id)" class="collapse-icon">
                              <ArrowDown />
                            </el-icon>
                            <el-icon v-else class="expand-icon">
                              <ArrowRight />
                            </el-icon>
                          </template>
                          <Document v-else />
                        </el-icon>
                        <span :class="{ 'is-file': data.isFile, 'is-folder': !data.isFile }">{{ node.label }}</span>
                        <span v-if="data.isFile && data.lineRange && (data.lineRange.start || data.lineRange.end)" class="line-range-badge">
                          <el-tag type="success" size="small" class="range-tag">
                            <el-icon><Aim /></el-icon>
                            {{ data.lineRange.start || 1 }}-{{ data.lineRange.end || '末' }}行
                          </el-tag>
                        </span>
                        <span v-if="(data.errorCount || data.warningCount)" class="issue-count">
                          <el-tag type="warning" size="small" class="count-tag">
                            {{ (data.errorCount || 0) + (data.warningCount || 0) }} 缺陷
                          </el-tag>
                        </span>
                      </span>
                    </div>

                    <!-- 文件的问题列表 -->
                    <div v-if="data.isFile && data.issues.length && isFileExpanded(data.id)" class="file-issues">
                      <div 
                        v-for="issue in data.issues" 
                        :key="issue.line + issue.code"
                        class="issue-item"
                        :class="issue.severity"
                      >
                        <div class="issue-header">
                          <el-tag 
                            :type="getDefectTagType(issue.defectType)"
                            size="small"
                          >
                            {{ getDefectTypeName(issue.defectType) || '缺陷' }}
                          </el-tag>
                          <el-tag type="info" size="small" style="margin-left: 8px;">
                            行 {{ issue.line }}
                          </el-tag>
                          <span class="issue-code">{{ issue.code }}</span>
                        </div>
                        <div class="issue-description">{{ issue.description }}</div>
                        
                        <!-- 5种缺陷类型的特定信息 -->
                        <div v-if="issue.defectType" class="defect-specific-info">
                          <div class="defect-info-header">
                            <span class="defect-info-title">缺陷详情</span>
                          </div>
                          <div class="defect-info-content">
                            <!-- 通用：函数名优先显示 -->
                            <div class="detail-item" v-if="issue.function">
                              <span class="detail-label">函数:</span>
                              <span class="detail-value">{{ issue.function }}</span>
                            </div>
                            <!-- uninit - 未初始化内存 -->
                            <div v-if="issue.defectType === 'UNINIT'" class="defect-details uninit">
                              <div class="detail-item" v-if="issue.variable">
                                <span class="detail-label">变量名:</span>
                                <span class="detail-value">{{ issue.variable }}</span>
                              </div>
                              <div class="detail-item" v-if="issue.function">
                                <span class="detail-label">函数:</span>
                                <span class="detail-value">{{ issue.function }}</span>
                              </div>
                            </div>
                            
                            <!-- heapoob - 堆越界 -->
                            <div v-else-if="issue.defectType === 'HEAPOOB'" class="defect-details heapoob">
                              <div class="detail-item" v-if="issue.variable">
                                <span class="detail-label">变量名:</span>
                                <span class="detail-value">{{ issue.variable }}</span>
                              </div>
                              <div class="detail-item" v-if="issue.allocationSize">
                                <span class="detail-label">分配大小:</span>
                                <span class="detail-value">{{ issue.allocationSize }}</span>
                              </div>
                              <div class="detail-item" v-if="issue.function">
                                <span class="detail-label">函数:</span>
                                <span class="detail-value">{{ issue.function }}</span>
                              </div>
                            </div>
                            
                            <!-- concroob - 数组越界 -->
                            <div v-else-if="issue.defectType === 'CONCROOB'" class="defect-details concroob">
                              <div class="detail-item" v-if="issue.variable">
                                <span class="detail-label">数组名:</span>
                                <span class="detail-value">{{ issue.variable }}</span>
                              </div>
                              <div class="detail-item" v-if="issue.indexValue !== null && issue.indexValue !== undefined">
                                <span class="detail-label">索引值:</span>
                                <span class="detail-value">{{ issue.indexValue }}</span>
                              </div>
                              <div class="detail-item" v-if="issue.arraySize">
                                <span class="detail-label">数组大小:</span>
                                <span class="detail-value">{{ issue.arraySize }}</span>
                              </div>
                              <div class="detail-item" v-if="issue.function">
                                <span class="detail-label">函数:</span>
                                <span class="detail-value">{{ issue.function }}</span>
                              </div>
                            </div>
                            
                            <!-- userinput - 用户输入污点 -->
                            <div v-else-if="issue.defectType === 'USERINPUT'" class="defect-details userinput">
                              <div class="detail-item" v-if="issue.taintedVariable">
                                <span class="detail-label">污点变量:</span>
                                <span class="detail-value">{{ issue.taintedVariable }}</span>
                              </div>
                              <div class="detail-item" v-if="issue.function">
                                <span class="detail-label">函数:</span>
                                <span class="detail-value">{{ issue.function }}</span>
                              </div>
                            </div>
                            
                            <!-- uaf - 释放后使用 -->
                            <div v-else-if="issue.defectType === 'UAF'" class="defect-details uaf">
                              <div class="detail-item" v-if="issue.freedVariable">
                                <span class="detail-label">已释放变量:</span>
                                <span class="detail-value">{{ issue.freedVariable }}</span>
                              </div>
                              <div class="detail-item" v-if="issue.freeFunction">
                                <span class="detail-label">释放函数:</span>
                                <span class="detail-value">{{ issue.freeFunction }}</span>
                              </div>
                              <div class="detail-item" v-if="issue.function">
                                <span class="detail-label">使用函数:</span>
                                <span class="detail-value">{{ issue.function }}</span>
                              </div>
                            </div>
                          </div>
                        </div>
                        
                        <!-- 源码上下文展示 -->
                        <div v-if="data.content && issue.line" class="code-context-section">
                          <div class="code-context-header">
                            <span class="code-context-title">📍 源码上下文</span>
                            <el-tag size="small" type="info">第 {{ issue.line }} 行</el-tag>
                          </div>
                          <div class="code-context-container">
                            <div 
                              v-for="line in getCodeContext(data, issue.line)" 
                              :key="line.number"
                              class="context-line"
                              :class="{ 'error-line': line.isErrorLine }"
                            >
                              <span class="context-line-number">{{ line.number }}</span>
                              <span class="context-line-content">{{ line.content }}</span>
                            </div>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                </template>
              </el-tree>
              </el-card>
            </div>
            
            <!-- 如果没有分析结果，显示提示 -->
            <el-card v-else-if="!globalState.isLoggedIn || defectDisplayState.currentView === 'current'">
              <template #header>
                <div class="card-header">
                  <span>缺陷展示</span>
                </div>
              </template>
              <div class="no-results-content">
                <el-empty description="暂无分析结果">
                  <template #image>
                    <div class="empty-image">
                      <el-icon size="60"><Grid /></el-icon>
                    </div>
                  </template>
                  <el-button 
                    type="primary" 
                    @click="globalState.activeMenuItem = 'project-analysis'"
                  >
                    去新增项目页面开始分析
                  </el-button>
                </el-empty>
              </div>
            </el-card>
          </div>

          <!-- 报告导出 -->
          <div v-else-if="globalState.activeMenuItem === 'report-export'" class="content-section">
            <el-card>
              <template #header>
                <div class="card-header">
                  <span>报告导出</span>
                </div>
              </template>
              <div class="export-content">
                <!-- 导出类型选择 -->
                <div class="export-section">
                  <h3>📊 导出当前分析结果</h3>
                  <div v-if="analysisResult && analysisResult.summary" class="current-analysis-export">
                    <div class="analysis-info">
                      <div class="analysis-summary">
                        <div class="summary-item">
                          <span class="label">项目名称：</span>
                          <span class="value">{{ projectName || '未命名项目' }}</span>
                        </div>
                        <div class="summary-item">
                          <span class="label">分析文件：</span>
                          <span class="value">{{ analysisResult.summary.totalFiles }} 个</span>
                        </div>
                        <div class="summary-item">
                          <span class="label">发现问题：</span>
                          <span class="value">{{ analysisResult.summary.totalIssues }} 个</span>
                        </div>
                      </div>
                    </div>
                    
                    <div class="export-formats">
                      <div class="format-grid">
                        <!-- HTML -->
                        <div class="format-card html" @click="exportReport('html')">
                          <div class="format-icon">🌐</div>
                          <div class="format-info">
                            <h4>HTML 网页</h4>
                            <p>和缺陷分析页面完全一样！可直接打印为PDF</p>
                            <span class="format-ext">.html</span>
                          </div>
                        </div>
                        

                        
                        <!-- JSON -->
                        <div class="format-card json" @click="exportReport('json')">
                          <div class="format-icon">💾</div>
                          <div class="format-info">
                            <h4>JSON 数据</h4>
                            <p>结构化数据格式，便于程序处理和二次开发</p>
                            <span class="format-ext">.json</span>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                  
                  <div v-else class="no-analysis">
                    <el-empty description="暂无分析结果可导出">
                      <template #image>
                        <div class="empty-image">
                          <el-icon size="60"><DocumentCopy /></el-icon>
                        </div>
                      </template>
                      <el-button type="primary" @click="globalState.activeMenuItem = 'project-analysis'">
                        去分析页面开始分析
                      </el-button>
                    </el-empty>
                  </div>
                </div>

                <!-- 历史记录导出 -->
                <div v-if="globalState.isLoggedIn" class="export-section">
                  <h3>📚 导出历史分析记录</h3>
                  <div v-if="defectDisplayState.analysisHistory.length > 0" class="history-export">
                    <div class="history-list">
                      <div 
                        v-for="history in defectDisplayState.analysisHistory" 
                        :key="history.id"
                        class="history-item"
                      >
                        <div class="history-info">
                          <div class="history-name">{{ history.project_name }}</div>
                          <div class="history-date">{{ formatDateTime(history.created_at) }}</div>
                          <div class="history-stats">
                            文件: {{ history.total_files }} | 问题: {{ history.total_issues }}
                          </div>
                        </div>
                        <div class="history-actions">
                          <el-dropdown @command="(format) => exportHistoryReport(history.id, format)">
                            <el-button type="primary" size="small">
                              导出报告 <el-icon class="el-icon--right"><ArrowDown /></el-icon>
                            </el-button>
                            <template #dropdown>
                                              <el-dropdown-menu>
                  <el-dropdown-item command="html">🌐 HTML</el-dropdown-item>
                  <el-dropdown-item command="json">💾 JSON</el-dropdown-item>
                </el-dropdown-menu>
                            </template>
                          </el-dropdown>
                        </div>
                      </div>
                    </div>
                  </div>
                  
                  <div v-else class="no-history">
                    <el-empty description="暂无历史记录">
                      <el-button type="primary" @click="globalState.activeMenuItem = 'defect-display'">
                        查看分析历史
                      </el-button>
                    </el-empty>
                  </div>
                </div>

                <!-- 未登录提示 -->
                <div v-else class="login-required">
                  <el-alert
                    title="登录后可导出历史记录"
                    description="登录账号后，您可以导出所有保存的历史分析记录"
                    type="info"
                    show-icon
                    :closable="false"
                  >
                    <template #default>
                      <div style="margin-top: 10px;">
                        <el-button size="small" type="primary" @click="authState.showLoginDialog = true">
                          立即登录
                        </el-button>
                      </div>
                    </template>
                  </el-alert>
                </div>
              </div>
            </el-card>
          </div>

          <!-- 用户管理 -->
          <div v-else-if="globalState.activeMenuItem === 'personal-settings'" class="content-section personal-settings-page">
                <!-- 未登录状态 -->
            <div v-if="!globalState.isLoggedIn" class="not-logged-in-state">
              <el-card class="login-prompt-card">
                <div class="login-prompt-content">
                  <div class="prompt-illustration">
                    <div class="lock-icon-wrapper">
                      <el-icon class="lock-icon"><Lock /></el-icon>
                    </div>
                  </div>
                  <h2>🔒 需要登录</h2>
                  <p class="prompt-description">登录后即可访问个人设置，管理您的账号</p>
                  <div class="features-list">
                    <div class="feature-item">
                      <el-icon color="#8b5cf6"><Check /></el-icon>
                      <span>修改登录密码</span>
                    </div>
                    <div class="feature-item">
                      <el-icon color="#8b5cf6"><Check /></el-icon>
                      <span>查看个人信息</span>
                    </div>
                    <div class="feature-item">
                      <el-icon color="#8b5cf6"><Check /></el-icon>
                      <span>管理账号安全</span>
                    </div>
                  </div>
                      <div class="login-actions">
                        <el-button type="primary" size="large" @click="authState.showLoginDialog = true">
                          <el-icon><User /></el-icon>
                          立即登录
                        </el-button>
                        <el-button size="large" @click="authState.showRegisterDialog = true">
                      <el-icon><UserFilled /></el-icon>
                      注册账号
                        </el-button>
                      </div>
                    </div>
              </el-card>
                </div>

                <!-- 已登录状态 -->
            <div v-else class="settings-container">
              <!-- 左侧：用户信息卡片 -->
              <div class="settings-sidebar">
                <el-card class="profile-card">
                  <div class="profile-header">
                    <div class="avatar-wrapper">
                      <el-avatar :size="80" class="user-avatar-large">
                        <el-icon :size="40"><User /></el-icon>
                      </el-avatar>
                      <div class="avatar-badge" :class="globalState.userRole">
                        <el-icon v-if="globalState.userRole === 'admin'"><Star /></el-icon>
                        <el-icon v-else><User /></el-icon>
                    </div>
                    </div>
                    <div class="profile-info">
                      <h3 class="username">{{ globalState.currentUser.username }}</h3>
                      <p class="email">{{ globalState.currentUser.email }}</p>
                      <el-tag 
                        :type="globalState.userRole === 'admin' ? 'danger' : 'primary'" 
                        class="role-tag"
                        effect="light"
                      >
                        <el-icon v-if="globalState.userRole === 'admin'"><Star /></el-icon>
                        <el-icon v-else><User /></el-icon>
                        {{ globalState.userRole === 'admin' ? '管理员' : '普通用户' }}
                      </el-tag>
                    </div>
                  </div>
                </el-card>

                <!-- 快速操作 -->
                <el-card class="quick-actions-card">
                  <template #header>
                    <div class="card-section-title">
                      <el-icon><Grid /></el-icon>
                      <span>快速操作</span>
                    </div>
                  </template>
                  <div class="quick-actions">
                    <div class="quick-action-btn" @click="globalState.activeMenuItem = 'project-analysis'">
                      <el-icon color="#8b5cf6"><Document /></el-icon>
                      <span>新建分析</span>
                    </div>
                    <div class="quick-action-btn" @click="globalState.activeMenuItem = 'defect-display'">
                      <el-icon color="#06b6d4"><DataAnalysis /></el-icon>
                      <span>查看历史</span>
                    </div>
                  </div>
                </el-card>
              </div>

              <!-- 右侧：设置选项 -->
              <div class="settings-main">
                <!-- 账号安全 -->
                <el-card class="settings-section">
                  <template #header>
                    <div class="section-header">
                      <div class="section-title">
                        <el-icon><Lock /></el-icon>
                        <span>账号安全</span>
                      </div>
                      <el-tag type="success" size="small">已保护</el-tag>
                    </div>
                  </template>
                  <div class="settings-items">
                    <div class="setting-item change-password-section" @click="showChangePasswordDialog = true">
                      <div class="setting-icon">
                        <el-icon color="#8b5cf6"><Key /></el-icon>
                      </div>
                      <div class="setting-content">
                            <h4>修改密码</h4>
                        <p>定期更新密码，保护账号安全</p>
                          </div>
                      <div class="setting-action">
                        <el-icon><ArrowRight /></el-icon>
                        </div>
                    </div>
                      </div>
                    </el-card>

                <!-- 账号管理 -->
                <el-card class="settings-section">
                  <template #header>
                    <div class="section-header">
                      <div class="section-title">
                        <el-icon><Setting /></el-icon>
                        <span>账号管理</span>
                      </div>
                    </div>
                  </template>
                  <div class="settings-items">
                    <div class="setting-item" @click="logout">
                      <div class="setting-icon">
                        <el-icon color="#06b6d4"><SwitchButton /></el-icon>
                      </div>
                      <div class="setting-content">
                            <h4>退出登录</h4>
                            <p>安全退出当前账号</p>
                          </div>
                      <div class="setting-action">
                        <el-icon><ArrowRight /></el-icon>
                        </div>
                    </div>
                      </div>
                    </el-card>

                <!-- 危险区域 -->
                <el-card class="settings-section danger-section">
                  <template #header>
                    <div class="section-header">
                      <div class="section-title danger">
                        <el-icon><WarnTriangleFilled /></el-icon>
                        <span>危险区域</span>
                          </div>
                      <el-tag type="danger" size="small">谨慎操作</el-tag>
                        </div>
                  </template>
                  <div class="settings-items">
                    <div class="setting-item danger-item" @click="showDeleteAccountDialog = true">
                      <div class="setting-icon">
                        <el-icon color="#ef4444"><Delete /></el-icon>
                      </div>
                      <div class="setting-content">
                        <h4>注销账号</h4>
                        <p>永久删除账号和所有数据，此操作不可恢复</p>
                      </div>
                      <div class="setting-action">
                        <el-icon><ArrowRight /></el-icon>
                  </div>
                </div>
              </div>
            </el-card>
              </div>
            </div>
          </div>
        </el-main>
    </el-container>

    <!-- 登录对话框 -->
    <el-dialog v-model="authState.showLoginDialog" title="用户登录" width="400px">
      <el-form :model="authState.loginForm" label-width="80px">
        <el-form-item label="用户名">
          <el-input 
            v-model="authState.loginForm.username" 
            placeholder="请输入用户名"
            @keyup.enter="login"
          />
        </el-form-item>
        <el-form-item label="密码">
          <el-input 
            v-model="authState.loginForm.password" 
            type="password" 
            placeholder="请输入密码"
            @keyup.enter="login"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="authState.showLoginDialog = false">取消</el-button>
          <el-button type="primary" @click="login">登录</el-button>
        </span>
      </template>
    </el-dialog>

    <!-- 删除历史记录确认对话框 -->
    <el-dialog 
      v-model="defectDisplayState.showDeleteDialog" 
      title="删除分析记录" 
      width="450px"
      :before-close="cancelDelete"
    >
      <div class="delete-confirm-content">
        <div class="warning-icon">
          <el-icon size="48" color="#E6A23C"><WarnTriangleFilled /></el-icon>
        </div>
        <div class="delete-message">
          <p><strong>确定要删除这个分析记录吗？</strong></p>
          <p class="project-name-highlight">{{ defectDisplayState.deletingProjectName }}</p>
          <p class="warning-text">⚠️ 此操作不可撤销，删除后将无法恢复此分析记录和详细数据。</p>
        </div>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="cancelDelete">取消</el-button>
          <el-button type="danger" @click="deleteHistory">
            <el-icon><CircleClose /></el-icon>
            确认删除
          </el-button>
        </span>
      </template>
    </el-dialog>

    <!-- 注册对话框 -->
    <el-dialog v-model="authState.showRegisterDialog" title="用户注册" width="450px">
      <el-form :model="authState.registerForm" label-width="100px">
        <el-form-item label="用户名">
          <el-input 
            v-model="authState.registerForm.username" 
            placeholder="请输入用户名"
          />
        </el-form-item>
        <el-form-item label="邮箱">
          <el-input 
            v-model="authState.registerForm.email" 
            placeholder="请输入邮箱"
          />
        </el-form-item>
        <el-form-item label="密码">
          <el-input 
            v-model="authState.registerForm.password" 
            type="password" 
            placeholder="请输入密码"
          />
        </el-form-item>
        <el-form-item label="确认密码">
          <el-input 
            v-model="authState.registerForm.confirmPassword" 
            type="password" 
            placeholder="请再次输入密码"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="authState.showRegisterDialog = false">取消</el-button>
          <el-button type="primary" @click="register">注册</el-button>
        </span>
      </template>
    </el-dialog>

    <!-- 修改密码对话框 -->
    <el-dialog v-model="showChangePasswordDialog" title="修改密码" width="450px">
      <el-form :model="personalSettingsState.changePasswordForm" label-width="100px">
        <el-form-item label="当前密码">
          <el-input 
            v-model="personalSettingsState.changePasswordForm.oldPassword" 
            type="password" 
            placeholder="请输入当前密码"
            show-password
          />
        </el-form-item>
        <el-form-item label="新密码">
          <el-input 
            v-model="personalSettingsState.changePasswordForm.newPassword" 
            type="password" 
            placeholder="请输入新密码（至少6位）"
            show-password
          />
        </el-form-item>
        <el-form-item label="确认新密码">
          <el-input 
            v-model="personalSettingsState.changePasswordForm.confirmPassword" 
            type="password" 
            placeholder="请再次输入新密码"
            show-password
          />
        </el-form-item>
      </el-form>
      <div class="password-tips">
        <p><strong>密码要求：</strong></p>
        <ul>
          <li>长度至少6位</li>
          <li>建议包含字母和数字</li>
          <li>新密码不能与当前密码相同</li>
        </ul>
  </div>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="showChangePasswordDialog = false">取消</el-button>
          <el-button type="primary" @click="changePassword">确认修改</el-button>
        </span>
      </template>
    </el-dialog>

    <!-- 注销账号对话框 -->
    <el-dialog v-model="showDeleteAccountDialog" title="注销账号" width="500px">
      <div class="delete-account-warning">
        <div class="warning-icon">
          <el-icon size="64" color="#F56C6C"><WarnTriangleFilled /></el-icon>
        </div>
        <div class="warning-content">
          <h3>⚠️ 危险操作：注销账号</h3>
          <p><strong>请注意：此操作将永久删除您的账号和所有相关数据，包括：</strong></p>
          <ul>
            <li>个人账号信息</li>
            <li>所有分析历史记录</li>
            <li>项目分析数据</li>
            <li>系统设置和偏好</li>
          </ul>
          <p class="danger-text"><strong>此操作不可撤销！</strong></p>
        </div>
      </div>
      
      <el-form :model="personalSettingsState.deleteAccountForm" label-width="80px">
        <el-form-item label="确认密码">
          <el-input 
            v-model="personalSettingsState.deleteAccountForm.password" 
            type="password" 
            placeholder="请输入当前密码以确认注销"
            show-password
          />
        </el-form-item>
      </el-form>
      
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="showDeleteAccountDialog = false">取消</el-button>
          <el-button type="danger" @click="deleteAccount">
            <el-icon><CircleClose /></el-icon>
            确认注销账号
          </el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
/* ========== CSS变量定义 - 新的紫青渐变主题 ========== */
:root {
  --primary-color: #8b5cf6;
  --primary-light: #a78bfa;
  --primary-dark: #7c3aed;
  --secondary-color: #06b6d4;
  --secondary-light: #22d3ee;
  --secondary-dark: #0891b2;
  --success-color: #10b981;
  --warning-color: #f59e0b;
  --danger-color: #ef4444;
  --bg-gradient-start: #f9fafb;
  --bg-gradient-end: #f3f4f6;
  --card-bg: rgba(255, 255, 255, 0.8);
  --shadow-sm: 0 1px 2px rgba(139, 92, 246, 0.05);
  --shadow-md: 0 4px 6px rgba(139, 92, 246, 0.1);
  --shadow-lg: 0 10px 15px rgba(139, 92, 246, 0.15);
  --shadow-xl: 0 20px 25px rgba(139, 92, 246, 0.2);
}

.app-container {
  min-height: 100vh;
  height: 100vh;
  width: 100vw;
  background: linear-gradient(135deg, #faf5ff 0%, #f0fdfa 50%, #ecfeff 100%);
  position: relative;
  overflow: hidden;
}

.app-container::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: 
    radial-gradient(circle at 15% 50%, rgba(139, 92, 246, 0.08) 0%, transparent 50%),
    radial-gradient(circle at 85% 30%, rgba(6, 182, 212, 0.06) 0%, transparent 50%),
    radial-gradient(circle at 50% 80%, rgba(168, 85, 247, 0.05) 0%, transparent 50%);
  pointer-events: none;
  animation: float 20s ease-in-out infinite;
}

@keyframes float {
  0%, 100% { transform: translateY(0px); }
  50% { transform: translateY(-20px); }
}

.main-container {
  height: 100%;
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
}

/* ========== 现代化顶部导航栏 ========== */
.modern-header {
  background: rgba(255, 255, 255, 0.7);
  backdrop-filter: blur(20px) saturate(180%);
  border-bottom: 1px solid rgba(139, 92, 246, 0.1);
  box-shadow: 0 4px 24px rgba(139, 92, 246, 0.08);
  padding: 0 !important;
  height: auto !important;
  position: sticky;
  top: 0;
  z-index: 1000;
}

.header-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 32px;
  border-bottom: 1px solid rgba(139, 92, 246, 0.05);
}

.brand-area {
  display: flex;
  align-items: center;
}

.logo-wrapper {
  display: flex;
  align-items: center;
  gap: 12px;
}

.logo-icon {
  width: 42px;
  height: 42px;
  color: #8b5cf6;
  filter: drop-shadow(0 2px 4px rgba(139, 92, 246, 0.2));
  animation: pulse 2s ease-in-out infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.8; }
}

.brand-text {
  display: flex;
  flex-direction: column;
}

.brand-title {
  font-size: 24px;
  font-weight: 700;
  margin: 0;
  background: linear-gradient(135deg, #8b5cf6 0%, #06b6d4 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  letter-spacing: -0.5px;
}

.brand-subtitle {
  font-size: 12px;
  color: #64748b;
  font-weight: 500;
  margin-top: -2px;
}

.user-area {
  display: flex;
  align-items: center;
  gap: 16px;
}

.user-profile {
  cursor: pointer;
}

.user-badge {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 16px;
  background: linear-gradient(135deg, rgba(139, 92, 246, 0.1) 0%, rgba(6, 182, 212, 0.1) 100%);
  border-radius: 12px;
  border: 1px solid rgba(139, 92, 246, 0.2);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  cursor: pointer;
}

.user-badge:hover {
  background: linear-gradient(135deg, rgba(139, 92, 246, 0.15) 0%, rgba(6, 182, 212, 0.15) 100%);
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(139, 92, 246, 0.2);
}

.user-avatar {
  background: linear-gradient(135deg, #8b5cf6 0%, #06b6d4 100%);
}

.user-info-text {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.username {
  font-size: 14px;
  font-weight: 600;
  color: #1e293b;
}

.user-role {
  font-size: 11px;
  color: #64748b;
}

.dropdown-arrow {
  color: #94a3b8;
  transition: transform 0.3s ease;
}

.user-badge:hover .dropdown-arrow {
  transform: rotate(180deg);
}

.auth-actions {
  display: flex;
  gap: 12px;
}

.auth-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 10px 20px !important;
  border-radius: 10px !important;
  font-weight: 600 !important;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1) !important;
}

.auth-btn.primary {
  background: linear-gradient(135deg, #8b5cf6 0%, #06b6d4 100%) !important;
  border: none !important;
  color: white !important;
  box-shadow: 0 4px 14px rgba(139, 92, 246, 0.4);
}

.auth-btn.primary:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(139, 92, 246, 0.5);
}

/* ========== 横向导航菜单 ========== */
.nav-bar {
  padding: 0 24px;
  background: transparent;
}

.horizontal-menu {
  background: transparent !important;
  border-bottom: none !important;
}

:deep(.horizontal-menu .el-menu-item) {
  height: 50px;
  line-height: 50px;
  padding: 0 20px;
  margin: 0 4px;
  border-radius: 10px 10px 0 0;
  border-bottom: none !important;
  color: #64748b;
  font-weight: 500;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  position: relative;
}

:deep(.horizontal-menu .el-menu-item:hover) {
  background: rgba(139, 92, 246, 0.06);
  color: #8b5cf6;
}

:deep(.horizontal-menu .el-menu-item.is-active) {
  background: linear-gradient(135deg, rgba(139, 92, 246, 0.1) 0%, rgba(6, 182, 212, 0.1) 100%);
  color: #8b5cf6;
  font-weight: 600;
  border-bottom: 3px solid #8b5cf6 !important;
}

:deep(.horizontal-menu .el-menu-item.is-disabled) {
  opacity: 0.4;
  cursor: not-allowed;
}

.menu-item-content {
  display: flex;
  align-items: center;
  gap: 8px;
}

.menu-icon {
  font-size: 18px;
}

.menu-label {
  font-size: 14px;
}

.menu-badge {
  margin-left: 4px;
}

/* ========== 全局按钮样式 ========== */
:deep(.el-button) {
  border-radius: 10px;
  font-weight: 500;
  padding: 10px 20px;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  border: 1px solid transparent;
}

:deep(.el-button--primary) {
  background: linear-gradient(135deg, #8b5cf6 0%, #7c3aed 100%);
  border: none;
  color: white;
  box-shadow: 0 4px 14px rgba(139, 92, 246, 0.4);
}

:deep(.el-button--primary:hover) {
  background: linear-gradient(135deg, #7c3aed 0%, #6d28d9 100%);
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(139, 92, 246, 0.5);
}

:deep(.el-button--success) {
  background: linear-gradient(135deg, #06b6d4 0%, #0891b2 100%);
  border: none;
  color: white;
  box-shadow: 0 4px 14px rgba(6, 182, 212, 0.4);
}

:deep(.el-button--success:hover) {
  background: linear-gradient(135deg, #0891b2 0%, #0e7490 100%);
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(6, 182, 212, 0.5);
}

:deep(.el-button--warning) {
  background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%);
  border: none;
  color: white;
  box-shadow: 0 4px 14px rgba(245, 158, 11, 0.4);
}

:deep(.el-button--warning:hover) {
  background: linear-gradient(135deg, #d97706 0%, #b45309 100%);
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(245, 158, 11, 0.5);
}

:deep(.el-button--danger) {
  background: linear-gradient(135deg, #ef4444 0%, #dc2626 100%);
  border: none;
  color: white;
  box-shadow: 0 4px 14px rgba(239, 68, 68, 0.4);
}

:deep(.el-button--danger:hover) {
  background: linear-gradient(135deg, #dc2626 0%, #b91c1c 100%);
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(239, 68, 68, 0.5);
}

:deep(.el-button.is-loading) {
  pointer-events: none;
}

:deep(.el-button:not(.el-button--primary):not(.el-button--success):not(.el-button--warning):not(.el-button--danger)) {
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.08), rgba(37, 99, 235, 0.12));
  border: 1px solid rgba(59, 130, 246, 0.2);
  color: #3b82f6;
}

:deep(.el-button:not(.el-button--primary):not(.el-button--success):not(.el-button--warning):not(.el-button--danger):hover) {
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.15), rgba(37, 99, 235, 0.2));
  border-color: #3b82f6;
  color: #2563eb;
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(59, 130, 246, 0.2);
}

.auth-buttons .el-button {
  border-radius: 8px;
  font-weight: 500;
  padding: 8px 16px;
  transition: all 0.3s ease;
}

.auth-buttons .el-button:not(.el-button--primary) {
  color: #64748b;
  border-color: #e2e8f0;
  background: rgba(255, 255, 255, 0.8);
}

.auth-buttons .el-button:not(.el-button--primary):hover {
  color: #22c55e;
  border-color: #22c55e;
  background: rgba(34, 197, 94, 0.05);
  transform: translateY(-1px);
}

/* 侧边栏样式 */
.sidebar {
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(10px);
  border-right: 1px solid rgba(59, 130, 246, 0.2);
  box-shadow: 2px 0 20px rgba(59, 130, 246, 0.1);
  height: calc(100vh - 70px);
}

.sidebar-menu {
  border-right: none;
  background: transparent;
  height: 100%;
  padding: 20px 0;
}

:deep(.sidebar-menu .el-menu-item) {
  margin: 8px 16px;
  border-radius: 12px;
  background: transparent;
  border: none;
  height: auto;
  line-height: normal;
  padding: 14px 20px;
  transition: all 0.3s ease;
  position: relative;
  overflow: hidden;
  font-weight: 500;
  color: #64748b;
}

:deep(.sidebar-menu .el-menu-item) {
  color: #475569;
}

:deep(.sidebar-menu .el-menu-item:hover) {
  background: rgba(59, 130, 246, 0.15);
  color: #60a5fa;
  transform: translateX(4px);
}

:deep(.sidebar-menu .el-menu-item.is-active) {
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.2), rgba(37, 99, 235, 0.2));
  color: #3b82f6;
  font-weight: 600;
  border-left: 4px solid #3b82f6;
  box-shadow: 0 4px 16px rgba(59, 130, 246, 0.3);
}

:deep(.sidebar-menu .el-menu-item.is-active::before) {
  content: '';
  position: absolute;
  top: 0;
  left: -100%;
  width: 100%;
  height: 100%;
  background: linear-gradient(90deg, transparent, rgba(255,255,255,0.3), transparent);
  transition: left 0.6s ease;
}

:deep(.sidebar-menu .el-menu-item.is-active:hover::before) {
  left: 100%;
}

:deep(.sidebar-menu .el-menu-item.is-disabled) {
  opacity: 0.6;
  color: #94a3b8;
}

:deep(.sidebar-menu .el-menu-item .el-icon) {
  margin-right: 12px;
  font-size: 18px;
  transition: all 0.3s ease;
}

:deep(.sidebar-menu .el-menu-item:hover .el-icon) {
  transform: scale(1.1);
}

.menu-tag {
  margin-left: auto;
  font-size: 10px;
  padding: 2px 6px;
  border-radius: 4px;
  font-weight: 500;
}

/* ========== 主内容区域 ========== */
.modern-main {
  padding: 32px;
  height: calc(100vh - 146px);
  overflow-y: auto;
  background: transparent;
}

.modern-main::-webkit-scrollbar {
  width: 8px;
}

.modern-main::-webkit-scrollbar-track {
  background: rgba(139, 92, 246, 0.05);
  border-radius: 4px;
}

.modern-main::-webkit-scrollbar-thumb {
  background: linear-gradient(135deg, #8b5cf6 0%, #06b6d4 100%);
  border-radius: 4px;
}

.modern-main::-webkit-scrollbar-thumb:hover {
  background: linear-gradient(135deg, #7c3aed 0%, #0891b2 100%);
}

.content-section {
  max-width: 1600px;
  margin: 0 auto;
  width: 100%;
  position: relative;
  animation: fadeIn 0.5s ease-in-out;
}

@keyframes fadeIn {
  from {
    opacity: 0;
    transform: translateY(20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* ========== 通用卡片样式 ========== */
:deep(.el-card) {
  background: rgba(255, 255, 255, 0.7);
  backdrop-filter: blur(10px);
  border-radius: 16px;
  border: 1px solid rgba(139, 92, 246, 0.1);
  box-shadow: 0 4px 20px rgba(139, 92, 246, 0.08);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  margin-bottom: 24px;
  overflow: hidden;
}

:deep(.el-card:hover) {
  transform: translateY(-4px);
  box-shadow: 0 8px 30px rgba(139, 92, 246, 0.15);
  border-color: rgba(139, 92, 246, 0.2);
}

:deep(.el-card__header) {
  background: linear-gradient(135deg, rgba(139, 92, 246, 0.05) 0%, rgba(6, 182, 212, 0.05) 100%);
  border-bottom: 1px solid rgba(139, 92, 246, 0.1);
  padding: 20px 24px;
}

:deep(.el-card__body) {
  padding: 24px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 18px;
  font-weight: 600;
  color: #1e293b;
}

.card-header span:first-child {
  background: linear-gradient(135deg, #8b5cf6 0%, #06b6d4 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}

/* ========== 表单和输入控件样式 ========== */
:deep(.el-input__wrapper) {
  border-radius: 10px;
  border: 1px solid rgba(139, 92, 246, 0.2);
  box-shadow: 0 2px 8px rgba(139, 92, 246, 0.05);
  transition: all 0.3s ease;
  background: rgba(255, 255, 255, 0.8);
}

:deep(.el-input__wrapper:hover) {
  border-color: rgba(139, 92, 246, 0.4);
  box-shadow: 0 4px 12px rgba(139, 92, 246, 0.1);
}

:deep(.el-input__wrapper.is-focus) {
  border-color: #8b5cf6;
  box-shadow: 0 4px 16px rgba(139, 92, 246, 0.2);
}

:deep(.el-textarea__inner) {
  border-radius: 10px;
  border: 1px solid rgba(139, 92, 246, 0.2);
  transition: all 0.3s ease;
}

:deep(.el-textarea__inner:hover) {
  border-color: rgba(139, 92, 246, 0.4);
}

:deep(.el-textarea__inner:focus) {
  border-color: #8b5cf6;
  box-shadow: 0 4px 16px rgba(139, 92, 246, 0.2);
}

:deep(.el-input-number) {
  width: 100%;
}

:deep(.el-input-number .el-input__wrapper) {
  padding: 1px 15px;
}

/* 标签样式 */
:deep(.el-tag) {
  border-radius: 8px;
  font-weight: 500;
  padding: 4px 12px;
  border-width: 1px;
}

:deep(.el-tag--success) {
  background: linear-gradient(135deg, rgba(6, 182, 212, 0.1) 0%, rgba(5, 150, 105, 0.1) 100%);
  border-color: rgba(6, 182, 212, 0.3);
  color: #0891b2;
}

:deep(.el-tag--warning) {
  background: linear-gradient(135deg, rgba(245, 158, 11, 0.1) 0%, rgba(217, 119, 6, 0.1) 100%);
  border-color: rgba(245, 158, 11, 0.3);
  color: #d97706;
}

:deep(.el-tag--danger) {
  background: linear-gradient(135deg, rgba(239, 68, 68, 0.1) 0%, rgba(220, 38, 38, 0.1) 100%);
  border-color: rgba(239, 68, 68, 0.3);
  color: #dc2626;
}

:deep(.el-tag--primary) {
  background: linear-gradient(135deg, rgba(139, 92, 246, 0.1) 0%, rgba(124, 58, 237, 0.1) 100%);
  border-color: rgba(139, 92, 246, 0.3);
  color: #8b5cf6;
}

:deep(.el-tag--info) {
  background: rgba(100, 116, 139, 0.1);
  border-color: rgba(100, 116, 139, 0.3);
  color: #64748b;
}

/* 占位内容样式 */
.placeholder-content {
  padding: 40px 20px;
  text-align: center;
}

.placeholder-content p {
  margin: 20px 0;
  color: #64748b;
  font-size: 16px;
  font-weight: 500;
}

.placeholder-content ul {
  text-align: left;
  max-width: 400px;
  margin: 20px auto;
  color: #64748b;
  line-height: 1.8;
}

.placeholder-content li {
  margin: 8px 0;
  padding-left: 8px;
  position: relative;
}

.placeholder-content li::before {
  content: '✓';
  position: absolute;
  left: -12px;
  color: #22c55e;
  font-weight: bold;
}

/* 对话框样式优化 */

/* 对话框内按钮样式 */
.dialog-footer .el-button {
  border-radius: 8px;
  font-weight: 500;
  padding: 10px 20px;
  transition: all 0.3s ease;
}

.dialog-footer .el-button--primary {
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.15), rgba(37, 99, 235, 0.2));
  border: 1px solid rgba(59, 130, 246, 0.3);
  color: #2563eb;
  box-shadow: 0 2px 8px rgba(59, 130, 246, 0.2);
}

.dialog-footer .el-button--primary:hover {
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.25), rgba(37, 99, 235, 0.3));
  border-color: #3b82f6;
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(59, 130, 246, 0.3);
}

/* 用户下拉菜单样式 */
:deep(.el-dropdown-menu) {
  border-radius: 12px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.12);
  border: 1px solid rgba(255, 255, 255, 0.3);
  backdrop-filter: blur(10px);
}

:deep(.el-dropdown-menu .el-dropdown-menu__item) {
  padding: 12px 20px;
  color: #64748b;
  font-weight: 500;
  transition: all 0.3s ease;
}

:deep(.el-dropdown-menu .el-dropdown-menu__item:hover) {
  background: rgba(34, 197, 94, 0.08);
  color: #22c55e;
}

:deep(.el-dropdown-menu .el-dropdown-menu__item .el-icon) {
  margin-right: 8px;
  font-size: 16px;
}

/* 保持原有样式不变 */
.el-main {
  padding: 0;
  height: calc(100vh - 70px);
  overflow-y: auto;
}

.main-content {
  max-width: none;
  margin: 0;
  width: 100%;
  position: relative;
}

.framework-card {
  margin-bottom: 24px;
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(10px);
  border: 1px solid rgba(59, 130, 246, 0.2);
  box-shadow: 0 8px 32px rgba(59, 130, 246, 0.1);
  border-radius: 16px;
  overflow: hidden;
  transition: all 0.3s ease;
  animation: slideInFromTop 0.6s ease-out;
}

.framework-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 12px 40px rgba(0, 0, 0, 0.15);
}

.upload-card {
  margin-bottom: 24px;
  height: fit-content;
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(10px);
  border: 1px solid rgba(59, 130, 246, 0.2);
  box-shadow: 0 8px 32px rgba(59, 130, 246, 0.1);
  border-radius: 16px;
  overflow: hidden;
  transition: all 0.3s ease;
  animation: slideInFromLeft 0.6s ease-out 0.2s both;
}

.upload-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 12px 40px rgba(0, 0, 0, 0.15);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-weight: 600;
  font-size: 16px;
  color: #1e293b;
}

.card-header span {
  display: flex;
  align-items: center;
  gap: 8px;
}

.card-header .el-button {
  border-radius: 8px;
  font-weight: 500;
  padding: 8px 16px;
  transition: all 0.3s ease;
}

.card-header .el-button--primary {
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.15), rgba(37, 99, 235, 0.2));
  border: 1px solid rgba(59, 130, 246, 0.3);
  color: #2563eb;
  box-shadow: 0 2px 8px rgba(59, 130, 246, 0.2);
}

.card-header .el-button--primary:hover {
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.25), rgba(37, 99, 235, 0.3));
  border-color: #3b82f6;
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(59, 130, 246, 0.3);
}

.upload-area {
  min-height: 200px;
  border: 2px dashed rgba(100, 116, 139, 0.3);
  border-radius: 12px;
  padding: 32px;
  text-align: center;
  transition: all 0.3s ease;
  background: rgba(248, 250, 252, 0.5);
}

.upload-area.is-dragover {
  border-color: #22c55e;
  background: linear-gradient(135deg, rgba(34, 197, 94, 0.1), rgba(22, 163, 74, 0.1));
  transform: translateY(-2px);
  box-shadow: 0 8px 25px rgba(34, 197, 94, 0.15);
}

.upload-component {
  width: 100%;
  margin-top: 20px;
}

.upload-component :deep(.el-upload-dragger) {
  display: none;
}

.upload-trigger {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 40px 20px;
}

.upload-icon {
  font-size: 64px;
  color: #22c55e;
  margin-bottom: 16px;
  opacity: 0.8;
  transition: all 0.3s ease;
}

.upload-trigger:hover .upload-icon {
  color: #16a34a;
  transform: scale(1.05);
  opacity: 1;
}

.upload-text {
  color: #64748b;
  font-size: 16px;
  margin-bottom: 20px;
  font-weight: 500;
}

.upload-text p {
  margin: 0 0 16px 0;
  font-size: 16px;
}

.upload-buttons {
  display: flex;
  gap: 16px;
  justify-content: center;
}

.upload-buttons .el-button {
  padding: 12px 24px;
  border-radius: 10px;
  font-weight: 600;
  font-size: 14px;
  transition: all 0.3s ease;
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.15), rgba(37, 99, 235, 0.2));
  border: 1px solid rgba(59, 130, 246, 0.3);
  color: #2563eb;
  box-shadow: 0 4px 15px rgba(34, 197, 94, 0.4);
}

.upload-buttons .el-button:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 25px rgba(34, 197, 94, 0.6);
}

.file-stats {
  margin-top: 24px;
  text-align: center;
  padding: 20px 0;
  display: flex;
  flex-direction: column;
  gap: 20px;
  align-items: center;
}

.file-stats .el-button {
  padding: 14px 32px;
  border-radius: 12px;
  font-weight: 600;
  font-size: 16px;
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.15), rgba(37, 99, 235, 0.2));
  border: 1px solid rgba(59, 130, 246, 0.3);
  color: #2563eb;
  box-shadow: 0 4px 15px rgba(34, 197, 94, 0.4);
  transition: all 0.3s ease;
}

.file-stats .el-button:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 8px 25px rgba(34, 197, 94, 0.6);
}

.file-stats .el-button:disabled {
  background: #94a3b8;
  box-shadow: none;
}

/* 项目名称设置样式 */
.project-name-section {
  width: 100%;
  max-width: 600px;
}

.project-name-section :deep(.el-input__wrapper) {
  border-radius: 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
  transition: all 0.3s ease;
  border: 1px solid rgba(34, 197, 94, 0.2);
}

.project-name-section :deep(.el-input__wrapper:hover) {
  box-shadow: 0 4px 20px rgba(34, 197, 94, 0.15);
  border-color: rgba(34, 197, 94, 0.4);
}

.project-name-section :deep(.el-input__wrapper.is-focus) {
  box-shadow: 0 4px 20px rgba(34, 197, 94, 0.25);
  border-color: #22c55e;
}

.project-name-section :deep(.el-input-group__prepend) {
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.15), rgba(37, 99, 235, 0.2));
  border: 1px solid rgba(59, 130, 246, 0.3);
  color: #2563eb;
  font-weight: 500;
}

/* 时间限制设置样式 */
.time-limit-section {
  width: 100%;
  max-width: 600px;
  margin-top: 20px;
}

.time-limit-section :deep(.el-input-number) {
  width: 100%;
}

.time-limit-section :deep(.el-input__wrapper) {
  border-radius: 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
  transition: all 0.3s ease;
  border: 1px solid rgba(245, 158, 11, 0.2);
}

.time-limit-section :deep(.el-input__wrapper:hover) {
  box-shadow: 0 4px 20px rgba(245, 158, 11, 0.15);
  border-color: rgba(245, 158, 11, 0.4);
}

.time-limit-section :deep(.el-input__wrapper.is-focus) {
  box-shadow: 0 4px 20px rgba(245, 158, 11, 0.25);
  border-color: #f59e0b;
}

.time-limit-section :deep(.el-input-group__prepend) {
  background: linear-gradient(135deg, rgba(245, 158, 11, 0.15), rgba(217, 119, 6, 0.2));
  border: 1px solid rgba(245, 158, 11, 0.3);
  color: #d97706;
  font-weight: 500;
}

.time-limit-hint {
  margin-top: 8px;
  text-align: center;
}

/* 行号范围设置样式 */
.line-range-section {
  width: 100%;
  max-width: 600px;
  margin-top: 20px;
}

.line-range-card {
  border: 1px solid rgba(16, 185, 129, 0.2);
  background: rgba(16, 185, 129, 0.03);
}

.line-range-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
  color: #059669;
}

.line-range-inputs {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}

.line-range-inputs .el-input-number {
  flex: 1;
}

.line-range-separator {
  color: #64748b;
  font-weight: 600;
  font-size: 18px;
}

.line-range-hint {
  text-align: center;
}

/* 缺陷特定信息样式 */
.defect-specific-info {
  margin-top: 12px;
  padding: 12px;
  background: rgba(59, 130, 246, 0.05);
  border-radius: 8px;
  border: 1px solid rgba(59, 130, 246, 0.1);
}

.defect-info-header {
  margin-bottom: 8px;
}

.defect-info-title {
  font-weight: 600;
  color: #374151;
  font-size: 14px;
}

.defect-details {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.detail-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 4px 8px;
  background: rgba(255, 255, 255, 0.8);
  border-radius: 6px;
  border: 1px solid rgba(156, 163, 175, 0.2);
}

.detail-label {
  font-weight: 500;
  color: #6b7280;
  font-size: 12px;
}

.detail-value {
  font-weight: 600;
  color: #374151;
  font-size: 12px;
  font-family: 'Courier New', monospace;
}

/* 源码上下文样式 */
.code-context-section {
  margin-top: 12px;
  padding: 12px;
  background: rgba(16, 185, 129, 0.05);
  border-radius: 8px;
  border: 1px solid rgba(16, 185, 129, 0.2);
}

.code-context-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
  padding-bottom: 8px;
  border-bottom: 1px solid rgba(16, 185, 129, 0.2);
}

.code-context-title {
  font-weight: 600;
  color: #059669;
  font-size: 14px;
}

.code-context-container {
  background: #f9fafb;
  border-radius: 6px;
  padding: 8px;
  overflow-x: auto;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
}

.context-line {
  display: flex;
  padding: 4px 8px;
  min-height: 24px;
  line-height: 24px;
  transition: background-color 0.2s;
}

.context-line:hover {
  background-color: rgba(16, 185, 129, 0.05);
}

.context-line.error-line {
  background-color: rgba(239, 68, 68, 0.1);
  border-left: 3px solid #ef4444;
  padding-left: 5px;
  font-weight: 600;
}

.context-line-number {
  display: inline-block;
  min-width: 40px;
  text-align: right;
  color: #9ca3af;
  font-size: 12px;
  margin-right: 12px;
  user-select: none;
  flex-shrink: 0;
}

.error-line .context-line-number {
  color: #ef4444;
  font-weight: 600;
}

.context-line-content {
  color: #374151;
  font-size: 13px;
  white-space: pre;
  flex: 1;
}

.error-line .context-line-content {
  color: #dc2626;
}

/* 不同缺陷类型的颜色主题 */
.defect-details.uninit .detail-item {
  border-color: rgba(239, 68, 68, 0.3);
  background: rgba(239, 68, 68, 0.05);
}

.defect-details.heapoob .detail-item {
  border-color: rgba(239, 68, 68, 0.3);
  background: rgba(239, 68, 68, 0.05);
}

.defect-details.concroob .detail-item {
  border-color: rgba(245, 158, 11, 0.3);
  background: rgba(245, 158, 11, 0.05);
}

.defect-details.userinput .detail-item {
  border-color: rgba(245, 158, 11, 0.3);
  background: rgba(245, 158, 11, 0.05);
}

.defect-details.uaf .detail-item {
  border-color: rgba(239, 68, 68, 0.3);
  background: rgba(239, 68, 68, 0.05);
}

/* 统一缺陷样式 */
.summary-item.defect {
  background: linear-gradient(135deg, rgba(245, 158, 11, 0.1), rgba(217, 119, 6, 0.15));
  border: 1px solid rgba(245, 158, 11, 0.2);
}

.summary-item.defect .summary-icon {
  color: #f59e0b;
}

/* 全局按钮样式统一 */
.el-button--primary {
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.15), rgba(37, 99, 235, 0.2)) !important;
  border: 1px solid rgba(59, 130, 246, 0.3) !important;
  color: #2563eb !important;
}

.el-button--primary:hover {
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.25), rgba(37, 99, 235, 0.3)) !important;
  border-color: #3b82f6 !important;
}

.result-content {
  margin-top: 20px;
}

.issue-list {
  padding: 10px;
}

.issue-item {
  margin-bottom: 15px;
  padding: 10px;
  border: 1px solid #e6e6e6;
  border-radius: 4px;
}

.issue-description {
  margin: 10px 0;
}

.issue-location {
  color: #909399;
  font-size: 0.9em;
}

.code-example {
  background-color: #f8f9fa;
  padding: 15px;
  border-radius: 4px;
  margin-top: 10px;
}

.code-example pre {
  margin: 0;
  white-space: pre-wrap;
}

.framework-info-section {
  margin-top: 20px;
  padding: 20px;
  border-top: 1px solid #e6e6e6;
}

.framework-info-section h3 {
  margin-bottom: 10px;
  color: #606266;
  font-size: 16px;
}

.framework-info {
  margin-top: 16px;
}

.framework-info p {
  color: #475569;
  font-size: 15px;
  margin-bottom: 16px;
  line-height: 1.6;
  font-weight: 500;
}

.framework-list {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  padding: 8px 0;
}

.framework-tag {
  margin: 2px;
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.15), rgba(37, 99, 235, 0.2));
  color: white;
  border: none;
  font-weight: 500;
  padding: 6px 12px;
  border-radius: 8px;
  box-shadow: 0 2px 8px rgba(34, 197, 94, 0.3);
  transition: all 0.3s ease;
}

.framework-tag:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 16px rgba(34, 197, 94, 0.4);
}

.framework-info-collapse {
  margin-top: 12px;
  background: rgba(255, 255, 255, 0.8);
  border-radius: 12px;
  box-shadow: 0 4px 16px rgba(0,0,0,0.08);
  border: 1px solid rgba(255, 255, 255, 0.3);
}

:deep(.framework-info-collapse .el-collapse-item__header) {
  font-size: 15px;
  font-weight: 600;
  color: #2c3e50;
  background: rgba(248, 250, 252, 0.8);
  border-radius: 12px 12px 0 0;
  border: none;
  padding: 12px 20px;
}

:deep(.framework-info-collapse .el-collapse-item__content) {
  background: rgba(255, 255, 255, 0.9);
  padding: 16px 20px 20px 20px;
  border: none;
}

:deep(.framework-info-collapse .el-collapse-item) {
  border: none;
  margin-bottom: 8px;
  border-radius: 12px;
  overflow: hidden;
}

:deep(.framework-info-collapse .el-collapse-item:last-child) {
  margin-bottom: 0;
}

.framework-group {
  margin-bottom: 24px;
}

.framework-group:last-child {
  margin-bottom: 0;
}

.framework-group-title {
  font-weight: 600;
  color: #475569;
  margin: 0 0 12px 0;
  font-size: 16px;
  padding: 8px 12px;
  background: rgba(248, 250, 252, 0.8);
  border-radius: 8px;
  border-left: 4px solid #22c55e;
}



.framework-lang {
  color: #909399;
  font-size: 12px;
  margin-left: 4px;
}

.file-tree-section {
  margin-top: 20px;
  padding: 20px;
  border-top: 1px solid #e6e6e6;
  text-align: left;
}

.file-tree-section h3 {
  margin-bottom: 10px;
  color: #606266;
  font-size: 16px;
}

.folder-icon {
  color: #e6a23c;
}

.file-icon {
  color: #409EFF;
}

.is-folder {
  font-weight: bold;
  color: #303133;
}

.is-file {
  color: #606266;
}

.custom-tree-node {
  display: flex;
  align-items: center;
  font-size: 14px;
  width: 100%;
}

.tree-icon {
  margin-right: 8px;
  font-size: 16px;
}

.file-count {
  margin-top: 10px;
  text-align: right;
  color: #909399;
  font-size: 14px;
}

.file-tree {
  max-height: 400px;
  overflow-y: auto;
  border: 1px solid #e6e6e6;
  border-radius: 4px;
  padding: 10px;
  background-color: #fff;
}

:deep(.el-tree-node__content) {
  height: auto;
  min-height: 32px;
}

:deep(.el-tree-node__children) {
  overflow: visible;
}

:deep(.el-tree-node__content:hover) {
  background-color: #f5f7fa;
}

:deep(.el-tree) {
  background-color: transparent;
}

:deep(.el-tree-node:focus > .el-tree-node__content) {
  background-color: #f5f7fa;
}

.line-range-badge {
  margin-left: 8px;
}

.range-tag {
  display: flex;
  align-items: center;
  gap: 4px;
  background: rgba(16, 185, 129, 0.1);
  border-color: rgba(16, 185, 129, 0.3);
  color: #059669;
}

.issue-count {
  margin-left: auto;
  display: flex;
  gap: 8px;
}

.count-tag {
  font-size: 12px;
  height: 20px;
  line-height: 18px;
  padding: 0 6px;
}

.file-content-section {
  margin-top: 20px;
  border: 1px solid #e6e6e6;
  border-radius: 4px;
}

.file-title {
  font-weight: bold;
  margin-right: 10px;
}

.issue-summary {
  color: #909399;
  font-size: 0.9em;
}

.file-content {
  margin: 10px 0 10px 24px;
  background: #ffffff;
  border-radius: 8px;
  overflow: hidden;
  border: 1px solid #e6e6e6;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.05);
}

.code-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 16px;
  background: #f8f9fa;
  border-bottom: 1px solid #e6e6e6;
  font-size: 12px;
  color: #606266;
}

.file-language {
  font-weight: 600;
  color: #409EFF;
}

.file-size {
  color: #909399;
}

.code-container {
  position: relative;
  max-height: 400px;
  overflow: auto;
}

.code-block {
  margin: 0;
  padding: 8px 0;
  font-family: 'JetBrains Mono', 'Fira Code', Consolas, Monaco, 'Courier New', monospace;
  line-height: 1.5;
  font-size: 13px;
  background: transparent;
}

.code-line {
  display: flex;
  min-height: 24px;
  padding: 0 40px 0 0;
  transition: background-color 0.2s;
}

.code-line:hover {
  background-color: #f8f9fa;
}

.code-line.has-issue {
  background-color: transparent;
}

.line-number {
  min-width: 3.5em;
  padding-right: 1em;
  text-align: right;
  color: #909399;
  font-size: 12px;
  user-select: none;
  border-right: 1px solid #ebeef5;
  margin-right: 1em;
  font-family: 'JetBrains Mono', 'Fira Code', Consolas, Monaco, 'Courier New', monospace;
}

.line-content {
  flex: 1;
  padding-left: 1em;
  white-space: pre;
}

.line-content :deep(span) {
  font-family: 'JetBrains Mono', 'Fira Code', Consolas, Monaco, 'Courier New', monospace;
}

.issue-marker {
  position: absolute;
  right: 10px;
  cursor: pointer;
  z-index: 1;
  transition: transform 0.2s;
}

.issue-marker:hover {
  transform: scale(1.2);
}

.issue-marker.error {
  color: #f56c6c;
}

.issue-marker.warning {
  color: #e6a23c;
}

.issue-marker :deep(.el-icon) {
  font-size: 16px;
  filter: drop-shadow(0 2px 4px rgba(0, 0, 0, 0.1));
}

/* 滚动条样式 */
.code-container::-webkit-scrollbar {
  width: 8px;
  height: 8px;
}

.code-container::-webkit-scrollbar-track {
  background: #f8f9fa;
  border-radius: 4px;
}

.code-container::-webkit-scrollbar-thumb {
  background: #dcdfe6;
  border-radius: 4px;
}

.code-container::-webkit-scrollbar-thumb:hover {
  background: #c0c4cc;
}

/* 添加代码高亮相关样式 */
:deep(.hljs) {
  background: transparent;
  padding: 0;
}

:deep(.hljs-keyword),
:deep(.hljs-built_in) {
  color: #d73a49;
}

:deep(.hljs-string) {
  color: #032f62;
}

:deep(.hljs-comment) {
  color: #6a737d;
}

:deep(.hljs-number) {
  color: #005cc5;
}

:deep(.hljs-function) {
  color: #6f42c1;
}



.result-summary {
  margin-bottom: 24px;
}

.detected-frameworks {
  margin-top: 24px;
  padding: 20px;
  background: linear-gradient(135deg, rgba(34, 197, 94, 0.05), rgba(22, 163, 74, 0.05));
  border-radius: 12px;
  border: 1px solid rgba(34, 197, 94, 0.2);
  box-shadow: 0 4px 12px rgba(34, 197, 94, 0.1);
}

.detected-frameworks h4 {
  margin: 0 0 16px 0;
  color: #16a34a;
  font-size: 18px;
  font-weight: 700;
}

.framework-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.framework-result-tag {
  font-size: 15px;
  padding: 10px 18px;
  margin: 0;
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.15), rgba(37, 99, 235, 0.2));
  color: white;
  border: none;
  border-radius: 20px;
  font-weight: 600;
  box-shadow: 0 4px 12px rgba(34, 197, 94, 0.3);
  transition: all 0.3s ease;
  position: relative;
  overflow: hidden;
}

.framework-result-tag::before {
  content: '';
  position: absolute;
  top: 0;
  left: -100%;
  width: 100%;
  height: 100%;
  background: linear-gradient(90deg, transparent, rgba(255,255,255,0.3), transparent);
  transition: left 0.6s ease;
}

.framework-result-tag:hover {
  transform: translateY(-2px) scale(1.05);
  box-shadow: 0 8px 20px rgba(34, 197, 94, 0.4);
}

.framework-result-tag:hover::before {
  left: 100%;
}

.framework-result-tag .file-count-badge {
  margin-left: 8px;
  padding: 2px 8px;
  background: rgba(255, 255, 255, 0.2);
  border-radius: 10px;
  font-size: 12px;
  font-weight: 500;
}

.no-frameworks-detected {
  margin-top: 24px;
  padding: 20px;
  background: linear-gradient(135deg, rgba(148, 163, 184, 0.05), rgba(100, 116, 139, 0.05));
  border-radius: 12px;
  border: 1px solid rgba(148, 163, 184, 0.2);
  box-shadow: 0 4px 12px rgba(148, 163, 184, 0.1);
}

.no-frameworks-detected h4 {
  margin: 0 0 12px 0;
  color: #475569;
  font-size: 16px;
  font-weight: 700;
  display: flex;
  align-items: center;
}

.no-frameworks-detected p {
  margin: 0;
  color: #64748b;
  font-size: 15px;
  line-height: 1.6;
  font-weight: 500;
}

.file-framework {
  margin-left: 12px;
  margin-right: 6px;
}

.framework-file-tag {
  font-size: 12px;
  padding: 4px 10px;
  border-radius: 12px;
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.15), rgba(37, 99, 235, 0.2));
  color: white;
  border: none;
  font-weight: 600;
  box-shadow: 0 2px 6px rgba(34, 197, 94, 0.3);
  transition: all 0.3s ease;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.framework-file-tag:hover {
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(34, 197, 94, 0.4);
}

.summary-item {
  background: #f8f9fa;
  border-radius: 8px;
  padding: 16px;
  text-align: center;
}

.summary-item.error .summary-value {
  color: #f56c6c;
}

.summary-item.warning .summary-value {
  color: #e6a23c;
}

.summary-label {
  color: #606266;
  font-size: 14px;
  margin-bottom: 8px;
}

.summary-value {
  font-size: 24px;
  font-weight: 600;
  color: #303133;
}

.file-header {
  display: flex;
  align-items: center;
  gap: 12px;
}

.file-name {
  font-weight: 500;
}

.issue-tags {
  display: flex;
  gap: 8px;
}

.issue-tag {
  font-size: 12px;
}

.issues-list {
  padding: 0 12px;
}

.issue-item {
  margin: 16px 0;
  padding: 16px;
  border-radius: 8px;
  background: #fff;
  border: 1px solid #ebeef5;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.05);
}

.issue-item.error {
  border-left: 4px solid #f56c6c;
}

.issue-item.warning {
  border-left: 4px solid #e6a23c;
}

.issue-item.info {
  border-left: 4px solid #e6a23c;
}

.issue-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
  padding-bottom: 12px;
  border-bottom: 1px solid #ebeef5;
}

.issue-code {
  font-family: 'JetBrains Mono', monospace;
  color: #606266;
  font-size: 13px;
}

.issue-location {
  color: #909399;
  font-size: 13px;
}

.issue-description {
  color: #303133;
  margin-bottom: 16px;
  font-size: 14px;
  line-height: 1.6;
}

.issue-suggestion,
.issue-example {
  margin-top: 12px;
  font-size: 13px;
}

.suggestion-label,
.example-label {
  color: #606266;
  margin-bottom: 8px;
  font-weight: 500;
}

.suggestion-content {
  color: #606266;
  line-height: 1.6;
  padding: 12px;
  background: #f0f9eb;
  border-radius: 4px;
}

.code-block {
  background: #f8f9fa;
  border-radius: 4px;
  padding: 12px;
  border: 1px solid #ebeef5;
}

.code-block pre {
  margin: 0;
  font-family: 'JetBrains Mono', monospace;
  font-size: 13px;
  line-height: 1.5;
  white-space: pre-wrap;
}

:deep(.el-collapse-item__header) {
  font-size: 15px;
  padding: 12px;
}

:deep(.el-collapse-item__content) {
  padding: 0 12px 12px;
}

/* 移除原有的问题标记相关样式 */
.code-line.has-issue {
  background-color: transparent;
}

.issue-marker {
  display: none;
}

/* 添加新的样式 */
.issue-context {
  margin: 16px 0;
  border: 1px solid #ebeef5;
  border-radius: 6px;
  overflow: hidden;
}

.context-header {
  display: flex;
  align-items: center;
  padding: 8px 12px;
  background: #f8f9fa;
  border-bottom: 1px solid #ebeef5;
}

.context-title {
  font-weight: 500;
  color: #606266;
  margin-right: 8px;
}

.context-file {
  color: #409EFF;
  font-family: 'JetBrains Mono', monospace;
  font-size: 13px;
}

.context-code {
  background: #fafafa;
  padding: 8px 0;
  overflow-x: auto;
}

.context-line {
  display: flex;
  padding: 0 12px;
  min-height: 24px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 13px;
  line-height: 1.5;
  transition: background-color 0.2s;
}

.context-line:hover {
  background-color: #f5f7fa;
}

.context-line.is-target {
  background-color: #fff5f5;
  border-left: 2px solid #f56c6c;
}

.context-line .line-number {
  min-width: 3em;
  padding-right: 1em;
  text-align: right;
  color: #909399;
  user-select: none;
  border-right: 1px solid #ebeef5;
  margin-right: 1em;
}

.context-line .line-content {
  flex: 1;
  white-space: pre;
}

.suggestion-header {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #67c23a;
  margin-bottom: 8px;
}

.example-header {
  color: #409EFF;
  margin-bottom: 8px;
  font-weight: 500;
}

/* ========== 缺陷展示树形结构样式 ========== */
.issues-tree {
  background: transparent;
  margin-top: 16px;
}

:deep(.issues-tree .el-tree-node__content) {
  padding: 8px 12px;
  border-radius: 10px;
  transition: all 0.3s ease;
  margin-bottom: 4px;
}

:deep(.issues-tree .el-tree-node__content:hover) {
  background: linear-gradient(135deg, rgba(139, 92, 246, 0.05) 0%, rgba(6, 182, 212, 0.05) 100%);
}

.tree-node-content {
  width: 100%;
}

.node-header.clickable {
  cursor: pointer;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  padding: 6px 12px;
  border-radius: 10px;
}

.node-header.clickable:hover {
  background: linear-gradient(135deg, rgba(139, 92, 246, 0.06) 0%, rgba(6, 182, 212, 0.06) 100%);
  transform: translateX(4px);
}

.expand-icon, .collapse-icon {
  transition: all 0.3s ease;
  color: #64748b;
}

.expand-icon:hover, .collapse-icon:hover {
  color: #8b5cf6;
  transform: scale(1.2) rotate(90deg);
}

.issues-section {
  margin-top: 20px;
}

.issues-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
  padding: 0 8px;
}

.issues-header h4 {
  margin: 0;
  color: #2c3e50;
  font-size: 16px;
  font-weight: 600;
}

.issues-controls {
  display: flex;
  gap: 8px;
}

.issues-controls .el-button {
  border-radius: 6px;
  font-size: 12px;
  padding: 6px 12px;
  background: rgba(34, 197, 94, 0.1);
  border: 1px solid rgba(34, 197, 94, 0.3);
  color: #22c55e;
  transition: all 0.3s ease;
}

.issues-controls .el-button:hover {
  background: rgba(34, 197, 94, 0.2);
  transform: translateY(-1px);
}

.node-header {
  display: flex;
  align-items: center;
  padding: 8px 0;
}

.custom-tree-node {
  display: flex;
  align-items: center;
  width: 100%;
}

.tree-icon {
  margin-right: 10px;
  font-size: 18px;
  transition: all 0.3s ease;
}

.folder-icon {
  color: #f59e0b;
  filter: drop-shadow(0 2px 4px rgba(245, 158, 11, 0.3));
}

.file-icon {
  color: #06b6d4;
  filter: drop-shadow(0 2px 4px rgba(6, 182, 212, 0.3));
}

.is-folder {
  font-weight: 600;
  color: #1e293b;
  color: #303133;
}

.is-file {
  color: #606266;
}

.file-issues {
  margin-left: 24px;
  padding: 8px 0;
}

:deep(.el-tree-node__content) {
  height: auto;
  min-height: 32px;
}

:deep(.el-tree-node__children) {
  overflow: visible;
}

:deep(.el-tree-node:focus > .el-tree-node__content) {
  background-color: transparent;
}

:deep(.el-tree-node__content:hover) {
  background-color: #f5f7fa;
}

/* ========== 自定义滚动条样式 ========== */
.context-code::-webkit-scrollbar {
  height: 8px;
  width: 8px;
}

.context-code::-webkit-scrollbar-track {
  background: rgba(139, 92, 246, 0.05);
  border-radius: 4px;
}

.context-code::-webkit-scrollbar-thumb {
  background: linear-gradient(135deg, #8b5cf6 0%, #06b6d4 100%);
  border-radius: 4px;
}

.context-code::-webkit-scrollbar-thumb:hover {
  background: linear-gradient(135deg, #7c3aed 0%, #0891b2 100%);
}

/* 通用滚动条样式 */
::-webkit-scrollbar {
  width: 10px;
  height: 10px;
}

::-webkit-scrollbar-track {
  background: rgba(139, 92, 246, 0.05);
  border-radius: 5px;
}

::-webkit-scrollbar-thumb {
  background: linear-gradient(135deg, rgba(139, 92, 246, 0.6) 0%, rgba(6, 182, 212, 0.6) 100%);
  border-radius: 5px;
  transition: all 0.3s ease;
}

::-webkit-scrollbar-thumb:hover {
  background: linear-gradient(135deg, #8b5cf6 0%, #06b6d4 100%);
}

/* ========== 动画效果定义 ========== */
@keyframes slideInFromTop {
  from {
    opacity: 0;
    transform: translateY(-40px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes slideInFromLeft {
  from {
    opacity: 0;
    transform: translateX(-40px);
  }
  to {
    opacity: 1;
    transform: translateX(0);
  }
}

@keyframes slideInFromRight {
  from {
    opacity: 0;
    transform: translateX(40px);
  }
  to {
    opacity: 1;
    transform: translateX(0);
  }
}

@keyframes scaleIn {
  from {
    opacity: 0;
    transform: scale(0.9);
  }
  to {
    opacity: 1;
    transform: scale(1);
  }
}

@keyframes shimmer {
  0% {
    background-position: -1000px 0;
  }
  100% {
    background-position: 1000px 0;
  }
}

/* 页面加载动画 */
.content-section > * {
  animation: slideInFromTop 0.6s cubic-bezier(0.4, 0, 0.2, 1) backwards;
}

.content-section > *:nth-child(1) {
  animation-delay: 0.1s;
}

.content-section > *:nth-child(2) {
  animation-delay: 0.2s;
}

.content-section > *:nth-child(3) {
  animation-delay: 0.3s;
}

.content-section > *:nth-child(4) {
  animation-delay: 0.4s;
}

/* ========== 对话框样式优化 ========== */
:deep(.el-dialog) {
  border-radius: 16px;
  border: 1px solid rgba(139, 92, 246, 0.1);
  box-shadow: 0 20px 60px rgba(139, 92, 246, 0.2);
  overflow: hidden;
}

:deep(.el-dialog__header) {
  background: linear-gradient(135deg, rgba(139, 92, 246, 0.05) 0%, rgba(6, 182, 212, 0.05) 100%);
  border-bottom: 1px solid rgba(139, 92, 246, 0.1);
  padding: 24px;
}

:deep(.el-dialog__title) {
  font-size: 20px;
  font-weight: 600;
  background: linear-gradient(135deg, #8b5cf6 0%, #06b6d4 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}

:deep(.el-dialog__body) {
  padding: 24px;
}

:deep(.el-dialog__footer) {
  padding: 20px 24px;
  border-top: 1px solid rgba(139, 92, 246, 0.1);
}

/* ========== 空状态样式 ========== */
:deep(.el-empty) {
  padding: 60px 0;
}

:deep(.el-empty__image) {
  width: 160px;
  height: 160px;
}

:deep(.el-empty__description) {
  margin-top: 20px;
  font-size: 16px;
  color: #64748b;
}

/* ========== 加载状态样式 ========== */
:deep(.el-loading-mask) {
  background-color: rgba(255, 255, 255, 0.8);
  backdrop-filter: blur(4px);
}

:deep(.el-loading-spinner .path) {
  stroke: #8b5cf6;
}

:deep(.el-loading-spinner .el-loading-text) {
  color: #8b5cf6;
  font-weight: 500;
}

/* ========== Dropdown 样式 ========== */
:deep(.el-dropdown-menu) {
  border-radius: 12px;
  border: 1px solid rgba(139, 92, 246, 0.1);
  box-shadow: 0 8px 24px rgba(139, 92, 246, 0.15);
  padding: 8px;
}

:deep(.el-dropdown-menu__item) {
  border-radius: 8px;
  padding: 10px 16px;
  transition: all 0.3s ease;
}

:deep(.el-dropdown-menu__item:hover) {
  background: linear-gradient(135deg, rgba(139, 92, 246, 0.1) 0%, rgba(6, 182, 212, 0.1) 100%);
  color: #8b5cf6;
}

/* 响应式设计 */
@media (max-width: 1200px) {
  .main-content {
    max-width: 95%;
    padding: 0 20px;
  }
}

@media (max-width: 768px) {
  .el-main {
    padding: 12px;
  }
  
  .main-content {
    max-width: 100%;
    padding: 0 8px;
  }
  
  .framework-card, .upload-card {
    margin-bottom: 16px;
    border-radius: 12px;
  }
  
  .el-header h1 {
    font-size: 22px;
  }
  
  .framework-list {
    gap: 6px;
  }
  
  .framework-tag {
    font-size: 12px;
    padding: 4px 8px;
  }
  
  .framework-result-tag {
    font-size: 14px;
    padding: 8px 16px;
  }
  
  .framework-file-tag {
    font-size: 11px;
    padding: 3px 8px;
  }
  
  .detected-frameworks h4 {
    font-size: 16px;
  }
}

@media (max-width: 480px) {
  .el-main {
    padding: 8px;
  }
  
  .framework-info p {
    font-size: 14px;
  }
  
  :deep(.framework-info-collapse .el-collapse-item__header) {
    font-size: 14px;
    padding: 10px 16px;
  }
  
  :deep(.framework-info-collapse .el-collapse-item__content) {
    padding: 12px 16px 16px 16px;
  }
  
  .framework-result-tag {
    font-size: 13px;
    padding: 6px 12px;
  }
  
  .framework-result-tag .file-count-badge {
    font-size: 11px;
    padding: 1px 6px;
  }
  
  .detected-frameworks h4 {
    font-size: 15px;
  }
}

/* ========== 缺陷展示页面样式 ========== */

.defect-display {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

/* 缺陷概览标题样式 */
.defect-title {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
}

.defect-main-title {
  font-size: 16px;
  font-weight: 600;
  color: #2c3e50;
}

.project-name-display {
  font-size: 14px;
  color: #60a5fa;
  font-weight: 500;
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.15), rgba(37, 99, 235, 0.15));
  padding: 4px 12px;
  border-radius: 8px;
  border: 1px solid rgba(59, 130, 246, 0.3);
}

/* 5种缺陷类型统计样式 */
.defect-types-overview {
  margin-top: 20px;
  padding: 20px;
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.9), rgba(248, 250, 252, 0.9));
  border-radius: 12px;
  border: 1px solid rgba(226, 232, 240, 0.8);
}

.defect-types-overview h4 {
  margin: 0 0 16px 0;
  font-size: 16px;
  font-weight: 600;
  color: #2c3e50;
  display: flex;
  align-items: center;
}

.defect-types-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 16px;
}

.defect-type-card {
  display: flex;
  align-items: center;
  padding: 16px;
  background: white;
  border-radius: 12px;
  border: 2px solid transparent;
  transition: all 0.3s ease;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
}

.defect-type-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.1);
}

.defect-type-card.error {
  border-color: #FF3B30;
  background: linear-gradient(135deg, rgba(255, 59, 48, 0.1), rgba(239, 68, 68, 0.1));
}

.defect-type-card.warning {
  border-color: #FF9500;
  background: linear-gradient(135deg, rgba(255, 149, 0, 0.1), rgba(245, 158, 11, 0.1));
}

.defect-type-icon {
  font-size: 32px;
  margin-right: 16px;
  flex-shrink: 0;
}

.defect-type-info {
  flex: 1;
}

.defect-type-name {
  font-size: 16px;
  font-weight: 600;
  color: #2c3e50;
  margin-bottom: 4px;
}

.defect-type-count {
  font-size: 24px;
  font-weight: 700;
  color: #1f2937;
  margin-bottom: 4px;
}

.defect-type-description {
  font-size: 12px;
  color: #6b7280;
  line-height: 1.4;
}

/* 缺陷类型预览样式 */
.defect-types-preview {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
  gap: 12px;
  margin-top: 16px;
}

.defect-type-preview {
  display: flex;
  align-items: center;
  padding: 12px;
  background: white;
  border-radius: 8px;
  border: 2px solid transparent;
  transition: all 0.3s ease;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.05);
}

.defect-type-preview:hover {
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}

.defect-type-preview.error {
  border-color: #FF3B30;
  background: linear-gradient(135deg, rgba(255, 59, 48, 0.05), rgba(239, 68, 68, 0.05));
}

.defect-type-preview.warning {
  border-color: #FF9500;
  background: linear-gradient(135deg, rgba(255, 149, 0, 0.05), rgba(245, 158, 11, 0.05));
}

.defect-type-preview-icon {
  font-size: 24px;
  margin-right: 12px;
  flex-shrink: 0;
}

.defect-type-preview-info {
  flex: 1;
}

.defect-type-preview-name {
  font-size: 14px;
  font-weight: 600;
  color: #2c3e50;
  margin-bottom: 2px;
}

.defect-type-preview-desc {
  font-size: 12px;
  color: #6b7280;
  line-height: 1.3;
}

/* 历史记录相关样式 */
.defect-view-selector-card {
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(10px);
  border: 1px solid rgba(255, 255, 255, 0.3);
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.1);
  border-radius: 16px;
  margin-bottom: 24px;
  overflow: hidden;
  transition: all 0.3s ease;
}

.defect-view-selector-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 12px 40px rgba(0, 0, 0, 0.15);
}

.history-section {
  margin-top: 16px;
}

.history-loading-wrapper {
  min-height: 200px;
}

.no-history {
  text-align: center;
  padding: 40px 20px;
}

.history-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.history-item {
  background: rgba(255, 255, 255, 0.8);
  border: 1px solid rgba(255, 255, 255, 0.5);
  border-radius: 12px;
  padding: 20px;
  cursor: pointer;
  transition: all 0.3s ease;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
}

.history-item:hover {
  background: rgba(255, 255, 255, 0.95);
  transform: translateY(-2px);
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.12);
  border-color: rgba(34, 197, 94, 0.3);
}

.history-item.active {
  background: linear-gradient(135deg, rgba(34, 197, 94, 0.1), rgba(22, 163, 74, 0.1));
  border: 2px solid #22c55e;
  transform: translateY(-2px);
  box-shadow: 0 8px 20px rgba(34, 197, 94, 0.2);
}

.history-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 16px;
}

.history-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.history-title {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
}

.history-title .el-icon {
  color: #22c55e;
  font-size: 18px;
}

.project-name {
  font-weight: 600;
  color: #2c3e50;
  font-size: 16px;
}

.history-date {
  color: #64748b;
  font-size: 14px;
  white-space: nowrap;
}

.delete-btn {
  opacity: 0;
  transition: all 0.3s ease;
  transform: scale(0.9);
}

.history-item:hover .delete-btn {
  opacity: 1;
  transform: scale(1);
}

.delete-btn:hover {
  transform: scale(1.1) !important;
  box-shadow: 0 4px 12px rgba(239, 68, 68, 0.4);
}

.history-stats {
  display: flex;
  gap: 20px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.stat-item {
  display: flex;
  align-items: center;
  gap: 6px;
  color: #64748b;
  font-size: 14px;
  font-weight: 500;
}

.stat-item .el-icon {
  font-size: 16px;
}

.stat-item.error {
  color: #ef4444;
}

.stat-item.warning {
  color: #f59e0b;
}

.history-frameworks {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.history-frameworks .framework-tag {
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.15), rgba(37, 99, 235, 0.2));
  color: white;
  border: none;
  font-weight: 500;
  font-size: 12px;
}

/* 分段选择器样式优化 */
:deep(.el-segmented) {
  background: rgba(248, 250, 252, 0.8);
  border-radius: 12px;
  padding: 4px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
}

:deep(.el-segmented__item) {
  border-radius: 8px;
  font-weight: 500;
  transition: all 0.3s ease;
}

:deep(.el-segmented__item.is-selected) {
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.15), rgba(37, 99, 235, 0.2));
  color: white;
  box-shadow: 0 2px 8px rgba(34, 197, 94, 0.3);
}

/* 删除确认对话框样式 */
.delete-confirm-content {
  display: flex;
  align-items: flex-start;
  gap: 20px;
  padding: 20px 0;
}

.warning-icon {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}

.delete-message {
  flex: 1;
}

.delete-message p {
  margin: 0 0 12px 0;
  line-height: 1.6;
}

.delete-message p:last-child {
  margin-bottom: 0;
}

.project-name-highlight {
  color: #22c55e;
  font-weight: 600;
  font-size: 16px;
  padding: 8px 12px;
  background: linear-gradient(135deg, rgba(34, 197, 94, 0.1), rgba(22, 163, 74, 0.1));
  border-radius: 8px;
  border-left: 4px solid #22c55e;
}

.warning-text {
  color: #E6A23C;
  font-size: 14px;
  font-weight: 500;
}

/* 删除对话框按钮样式 */
:deep(.el-dialog .dialog-footer .el-button--danger) {
  background: linear-gradient(135deg, rgba(239, 68, 68, 0.15), rgba(220, 38, 38, 0.2));
  border: 1px solid rgba(239, 68, 68, 0.3);
  color: #dc2626;
  font-weight: 500;
  transition: all 0.3s ease;
}

:deep(.el-dialog .dialog-footer .el-button--danger:hover) {
  background: linear-gradient(135deg, rgba(239, 68, 68, 0.25), rgba(220, 38, 38, 0.3));
  border-color: #ef4444;
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(239, 68, 68, 0.3);
}

/* 对话框统一样式 */
:deep(.el-dialog) {
  border-radius: 16px;
  border: 1px solid rgba(59, 130, 246, 0.2);
  box-shadow: 0 20px 60px rgba(59, 130, 246, 0.15);
}

:deep(.el-dialog__header) {
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.05), rgba(37, 99, 235, 0.05));
  border-bottom: 1px solid rgba(59, 130, 246, 0.1);
  border-radius: 16px 16px 0 0;
}

:deep(.el-dialog__title) {
  color: #1e293b;
  font-weight: 600;
}

:deep(.el-dialog__body) {
  background: rgba(255, 255, 255, 0.98);
}

/* 表单和输入框统一样式 */
:deep(.el-input__wrapper) {
  border-radius: 8px;
  border: 1px solid rgba(59, 130, 246, 0.2);
  transition: all 0.3s ease;
}

:deep(.el-input__wrapper:hover) {
  border-color: rgba(59, 130, 246, 0.4);
}

:deep(.el-input__wrapper.is-focus) {
  border-color: #3b82f6;
  box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.1);
}

:deep(.el-form-item__label) {
  color: #374151;
  font-weight: 500;
}

/* 标签样式统一 */
:deep(.el-tag) {
  border-radius: 6px;
  font-weight: 500;
}

:deep(.el-tag--success) {
  background: rgba(16, 185, 129, 0.1);
  border-color: rgba(16, 185, 129, 0.3);
  color: #059669;
}

:deep(.el-tag--primary) {
  background: rgba(59, 130, 246, 0.1);
  border-color: rgba(59, 130, 246, 0.3);
  color: #2563eb;
}

/* 历史记录代码提示样式 */
.history-code-notice {
  margin: 16px 0;
  padding: 16px;
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.05), rgba(37, 99, 235, 0.05));
  border: 1px solid rgba(59, 130, 246, 0.2);
  border-radius: 8px;
}

.notice-header {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #3b82f6;
  margin-bottom: 8px;
  font-weight: 500;
}

.notice-content {
  color: #64748b;
  font-size: 14px;
  line-height: 1.6;
}

.notice-content strong {
  color: #2c3e50;
  font-weight: 600;
}

.defect-overview-card,
.defect-category-card,
.defect-detail-card {
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(10px);
  border: 1px solid rgba(59, 130, 246, 0.2);
  box-shadow: 0 8px 32px rgba(59, 130, 246, 0.1);
  border-radius: 16px;
  overflow: hidden;
  transition: all 0.3s ease;
}

.defect-overview-card:hover,
.defect-category-card:hover,
.defect-detail-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 12px 40px rgba(0, 0, 0, 0.15);
}

.defect-summary {
  padding: 20px 0;
}

.summary-item {
  display: flex;
  align-items: center;
  padding: 20px;
  background: rgba(255, 255, 255, 0.8);
  border-radius: 12px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
  transition: all 0.3s ease;
  border: 1px solid rgba(255, 255, 255, 0.5);
}

.summary-item:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.12);
}

.summary-item.total .summary-icon {
  color: #6366f1;
}

.summary-item.issues .summary-icon {
  color: #3b82f6;
}

.summary-item.error .summary-icon {
  color: #ef4444;
}

.summary-item.warning .summary-icon {
  color: #f59e0b;
}

.summary-icon {
  margin-right: 16px;
  min-width: 48px;
  text-align: center;
  display: flex;
  align-items: center;
  justify-content: center;
}

.summary-icon .el-icon {
  font-size: 32px;
}

.summary-content {
  flex: 1;
}

.summary-value {
  font-size: 28px;
  font-weight: 700;
  line-height: 1;
  margin-bottom: 4px;
}

.summary-label {
  color: #64748b;
  font-size: 14px;
  font-weight: 500;
}

.detected-frameworks-defect {
  margin-top: 24px;
  padding: 20px;
  background: linear-gradient(135deg, rgba(34, 197, 94, 0.08), rgba(22, 163, 74, 0.08));
  border-radius: 12px;
  border: 1px solid rgba(34, 197, 94, 0.2);
}

.detected-frameworks-defect h4 {
  margin: 0 0 16px 0;
  color: #16a34a;
  font-size: 18px;
  font-weight: 700;
}

.framework-defect-tag {
  font-size: 16px;
  padding: 12px 20px;
  margin: 0 8px 8px 0;
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.15), rgba(37, 99, 235, 0.2));
  color: white;
  border: none;
  border-radius: 20px;
  font-weight: 600;
  box-shadow: 0 4px 12px rgba(34, 197, 94, 0.3);
  transition: all 0.3s ease;
}

.framework-defect-tag:hover {
  transform: translateY(-2px) scale(1.05);
  box-shadow: 0 8px 20px rgba(34, 197, 94, 0.4);
}

/* ========== 个人设置页面样式 ========== */
.personal-settings-page {
  max-width: 1400px;
  margin: 0 auto;
}

/* 未登录状态 */
.not-logged-in-state {
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 60vh;
}

.login-prompt-card {
  max-width: 500px;
  width: 100%;
  text-align: center;
}

.login-prompt-content {
  padding: 40px 20px;
}

.prompt-illustration {
  margin-bottom: 32px;
}

.lock-icon-wrapper {
  width: 100px;
  height: 100px;
  margin: 0 auto;
  border-radius: 50%;
  background: linear-gradient(135deg, rgba(139, 92, 246, 0.1) 0%, rgba(6, 182, 212, 0.1) 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  animation: pulse 2s ease-in-out infinite;
}

.lock-icon {
  font-size: 48px;
  color: #8b5cf6;
}

.login-prompt-content h2 {
  font-size: 28px;
  margin: 0 0 12px 0;
  background: linear-gradient(135deg, #8b5cf6 0%, #06b6d4 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}

.prompt-description {
  color: #64748b;
  font-size: 16px;
  margin-bottom: 32px;
}

.features-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
  margin-bottom: 32px;
  text-align: left;
  max-width: 300px;
  margin-left: auto;
  margin-right: auto;
}

.feature-item {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 15px;
  color: #475569;
}

.login-actions {
  display: flex;
  gap: 12px;
  justify-content: center;
  flex-wrap: wrap;
}

/* 已登录状态 - 双栏布局 */
.settings-container {
  display: grid;
  grid-template-columns: 360px 1fr;
  gap: 24px;
  align-items: start;
}

/* 左侧边栏 */
.settings-sidebar {
  display: flex;
  flex-direction: column;
  gap: 20px;
  position: sticky;
  top: 170px;
}

.profile-card {
  overflow: visible;
  background: linear-gradient(135deg, rgba(139, 92, 246, 0.03) 0%, rgba(6, 182, 212, 0.03) 100%);
}

.profile-header {
  text-align: center;
  padding: 32px 24px;
  position: relative;
}

.profile-header::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 100px;
  background: linear-gradient(135deg, rgba(139, 92, 246, 0.08) 0%, rgba(6, 182, 212, 0.08) 100%);
  border-radius: 16px 16px 0 0;
  z-index: 0;
}

.avatar-wrapper {
  position: relative;
  display: inline-block;
  margin-bottom: 24px;
  z-index: 1;
}

.user-avatar-large {
  background: linear-gradient(135deg, #8b5cf6 0%, #06b6d4 100%);
  box-shadow: 0 8px 32px rgba(139, 92, 246, 0.4);
  border: 4px solid white;
  transition: all 0.3s ease;
}

.user-avatar-large:hover {
  transform: scale(1.05);
  box-shadow: 0 12px 40px rgba(139, 92, 246, 0.5);
}

.avatar-badge {
  position: absolute;
  bottom: 4px;
  right: 4px;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: white;
  border: 3px solid white;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  z-index: 2;
}

.avatar-badge.admin {
  background: linear-gradient(135deg, #fbbf24 0%, #f59e0b 100%);
  color: white;
  animation: shine 2s ease-in-out infinite;
}

.avatar-badge.user {
  background: linear-gradient(135deg, #8b5cf6 0%, #7c3aed 100%);
  color: white;
}

@keyframes shine {
  0%, 100% { box-shadow: 0 4px 12px rgba(251, 191, 36, 0.4); }
  50% { box-shadow: 0 4px 20px rgba(251, 191, 36, 0.6); }
}

.profile-info {
  position: relative;
  z-index: 1;
  padding-bottom: 8px;
}

.username {
  font-size: 24px;
  font-weight: 700;
  margin: 0 0 10px 0;
  background: linear-gradient(135deg, #8b5cf6 0%, #06b6d4 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  letter-spacing: -0.5px;
}

.email {
  font-size: 14px;
  color: #64748b;
  margin: 0 0 16px 0;
  font-weight: 500;
}

.role-tag {
  font-size: 13px;
  padding: 8px 20px;
  border-radius: 20px;
  font-weight: 600;
  box-shadow: 0 2px 8px rgba(139, 92, 246, 0.2);
}

/* 快速操作卡片 */
.card-section-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 16px;
  font-weight: 600;
  color: #1e293b;
}

.quick-actions {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.quick-action-btn {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 20px;
  border-radius: 12px;
  background: linear-gradient(135deg, rgba(139, 92, 246, 0.05) 0%, rgba(6, 182, 212, 0.05) 100%);
  border: 1px solid rgba(139, 92, 246, 0.1);
  cursor: pointer;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.quick-action-btn:hover {
  background: linear-gradient(135deg, rgba(139, 92, 246, 0.1) 0%, rgba(6, 182, 212, 0.1) 100%);
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(139, 92, 246, 0.2);
  border-color: rgba(139, 92, 246, 0.3);
}

.quick-action-btn span {
  font-size: 13px;
  color: #475569;
  font-weight: 500;
}

/* 右侧主内容区 */
.settings-main {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.settings-section {
  transition: all 0.3s ease;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 18px;
  font-weight: 600;
  color: #1e293b;
}

.section-title.danger {
  color: #ef4444;
}

.settings-items {
  display: flex;
  flex-direction: column;
}

.setting-item {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 20px;
  cursor: pointer;
  border-radius: 12px;
  transition: all 0.3s ease;
  position: relative;
}

.setting-item:hover {
  background: linear-gradient(135deg, rgba(139, 92, 246, 0.05) 0%, rgba(6, 182, 212, 0.05) 100%);
}

.setting-item:not(:last-child)::after {
  content: '';
  position: absolute;
  bottom: 0;
  left: 60px;
  right: 20px;
  height: 1px;
  background: rgba(139, 92, 246, 0.1);
}

.setting-icon {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  background: linear-gradient(135deg, rgba(139, 92, 246, 0.1) 0%, rgba(6, 182, 212, 0.1) 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.setting-icon .el-icon {
  font-size: 24px;
}

.setting-content {
  flex: 1;
}

.setting-content h4 {
  margin: 0 0 4px 0;
  font-size: 16px;
  font-weight: 600;
  color: #1e293b;
}

.setting-content p {
  margin: 0;
  font-size: 14px;
  color: #64748b;
}

.setting-action {
  color: #94a3b8;
  transition: all 0.3s ease;
}

.setting-item:hover .setting-action {
  color: #8b5cf6;
  transform: translateX(4px);
}

/* 危险区域样式 */
.danger-section {
  border-color: rgba(239, 68, 68, 0.2);
  background: linear-gradient(135deg, rgba(239, 68, 68, 0.02) 0%, rgba(220, 38, 38, 0.02) 100%);
}

.danger-item:hover {
  background: rgba(239, 68, 68, 0.05);
}

.danger-item .setting-icon {
  background: rgba(239, 68, 68, 0.1);
}

.danger-item .setting-content h4 {
  color: #dc2626;
}

.danger-item .setting-content p {
  color: #f87171;
}

/* 响应式 */
@media (max-width: 1024px) {
  .settings-container {
    grid-template-columns: 1fr;
  }

  .settings-sidebar {
    position: static;
  }
}

/* 用户显示样式（替换原来的下拉菜单） */
.user-display {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 16px;
  background: rgba(34, 197, 94, 0.1);
  border-radius: 20px;
  color: #22c55e;
  font-weight: 500;
}

/* 对话框样式 */
.password-tips {
  margin-top: 16px;
  padding: 16px;
  background: rgba(59, 130, 246, 0.05);
  border-radius: 8px;
  border: 1px solid rgba(59, 130, 246, 0.2);
}

.password-tips p {
  margin: 0 0 8px 0;
  color: #3b82f6;
  font-weight: 600;
}

.password-tips ul {
  margin: 0;
  padding-left: 20px;
  color: #64748b;
}

.password-tips li {
  margin-bottom: 4px;
}

.delete-account-warning {
  text-align: center;
  margin-bottom: 24px;
}

.delete-account-warning .warning-icon {
  margin-bottom: 16px;
}

.delete-account-warning h3 {
  margin: 0 0 16px 0;
  color: #dc2626;
  font-size: 20px;
  font-weight: 700;
}

.delete-account-warning p {
  margin: 0 0 12px 0;
  color: #374151;
  text-align: left;
}

.delete-account-warning ul {
  text-align: left;
  margin: 12px 0;
  padding-left: 20px;
  color: #64748b;
}

.delete-account-warning li {
  margin-bottom: 8px;
}

.danger-text {
  color: #dc2626 !important;
  font-weight: 700 !important;
  text-align: center !important;
}

/* 未登录状态样式 */
.not-logged-in {
  padding: 40px 20px;
  text-align: center;
}

.login-prompt {
  max-width: 500px;
  margin: 0 auto;
}

.prompt-icon {
  margin-bottom: 24px;
}

.prompt-content h3 {
  margin: 0 0 16px 0;
  font-size: 24px;
  font-weight: 600;
  color: #2c3e50;
}

.prompt-content p {
  margin: 0 0 16px 0;
  font-size: 16px;
  color: #64748b;
  text-align: left;
}

.prompt-content ul {
  text-align: left;
  margin: 16px 0 32px 0;
  padding-left: 20px;
  color: #64748b;
}

.prompt-content li {
  margin-bottom: 8px;
  font-size: 15px;
}

.login-actions {
  display: flex;
  flex-direction: column;
  gap: 12px;
  align-items: center;
}

.login-actions .el-button {
  min-width: 200px;
  font-weight: 500;
}

/* 报告导出页面样式 */
.export-content {
  padding: 24px;
}

.export-section {
  margin-bottom: 40px;
}

.export-section h3 {
  margin: 0 0 20px 0;
  font-size: 20px;
  font-weight: 600;
  color: #2c3e50;
  border-left: 4px solid #3498db;
  padding-left: 12px;
}

.current-analysis-export {
  background: linear-gradient(135deg, rgba(52, 152, 219, 0.05), rgba(155, 89, 182, 0.05));
  border-radius: 12px;
  padding: 24px;
  border: 1px solid rgba(52, 152, 219, 0.1);
}

.analysis-info {
  margin-bottom: 24px;
}

.analysis-summary {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 16px;
}

.summary-item {
  background: white;
  padding: 16px;
  border-radius: 8px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
}

.summary-item .label {
  color: #7f8c8d;
  font-size: 14px;
  display: block;
  margin-bottom: 4px;
}

.summary-item .value {
  color: #2c3e50;
  font-size: 18px;
  font-weight: 600;
}

.format-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 20px;
  margin-top: 20px;
}

.format-card {
  background: white;
  border: 2px solid #ecf0f1;
  border-radius: 12px;
  padding: 24px;
  cursor: pointer;
  transition: all 0.3s ease;
  display: flex;
  align-items: center;
  gap: 16px;
  position: relative;
  overflow: hidden;
}

.format-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 8px 25px rgba(0, 0, 0, 0.1);
  border-color: #3498db;
}

.format-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 4px;
  background: linear-gradient(90deg, #3498db, #2980b9);
  transform: translateX(-100%);
  transition: transform 0.3s ease;
}

.format-card:hover::before {
  transform: translateX(0);
}

.format-icon {
  font-size: 32px;
  flex-shrink: 0;
}

.format-info {
  flex: 1;
}

.format-info h4 {
  margin: 0 0 8px 0;
  font-size: 16px;
  font-weight: 600;
  color: #2c3e50;
}

.format-info p {
  margin: 0 0 8px 0;
  font-size: 14px;
  color: #7f8c8d;
  line-height: 1.4;
}

.format-ext {
  background: linear-gradient(135deg, #667eea, #764ba2);
  color: white;
  padding: 4px 8px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 500;
}

/* 特定格式的颜色主题 */
.format-card.ppt:hover {
  border-color: #d35400;
}

.format-card.pdf:hover {
  border-color: #e74c3c;
}

.format-card.word:hover {
  border-color: #2980b9;
}

.format-card.excel:hover {
  border-color: #27ae60;
}

.format-card.html:hover {
  border-color: #f39c12;
}

.format-card.json:hover {
  border-color: #8e44ad;
}

.history-export {
  background: #f8f9fa;
  border-radius: 12px;
  padding: 20px;
}

.history-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.history-item {
  background: white;
  border: 1px solid #dee2e6;
  border-radius: 8px;
  padding: 20px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  transition: all 0.3s ease;
}

.history-item:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
  border-color: #3498db;
}

.history-info {
  flex: 1;
}

.history-name {
  font-size: 16px;
  font-weight: 600;
  color: #2c3e50;
  margin-bottom: 4px;
}

.history-date {
  font-size: 14px;
  color: #7f8c8d;
  margin-bottom: 4px;
}

.history-stats {
  font-size: 12px;
  color: #95a5a6;
}

.history-actions {
  flex-shrink: 0;
}

.no-analysis, .no-history {
  padding: 40px 20px;
  text-align: center;
}

.login-required {
  margin-top: 20px;
}

.category-header-content {
  display: flex;
  align-items: center;
  width: 100%;
}

.category-stats-collapse {
  border: none;
}

.category-stats-collapse .el-collapse-item__header {
  border: none;
  background: transparent;
  font-weight: 600;
  color: #374151;
}

.category-stats-collapse .el-collapse-item__content {
  padding: 0;
}

.category-stats {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.category-item {
  display: flex;
  align-items: center;
  padding: 16px;
  background: rgba(255, 255, 255, 0.6);
  border-radius: 12px;
  border: 1px solid rgba(255, 255, 255, 0.4);
  transition: all 0.3s ease;
}

.category-item:hover {
  background: rgba(255, 255, 255, 0.8);
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
}

.category-name {
  min-width: 120px;
  font-weight: 600;
  color: #374151;
}

.category-count {
  min-width: 60px;
  color: #6b7280;
  font-weight: 500;
}

.category-progress {
  flex: 1;
  margin-left: 20px;
}

/* 缺陷展示页面现在复用原有的树形展示样式 */

.no-results-content {
  text-align: center;
  padding: 40px 20px;
}

.empty-image {
  margin-bottom: 16px;
  display: flex;
  justify-content: center;
  color: #909399;
}

/* 响应式设计 - 缺陷展示 */
@media (max-width: 768px) {
  .defect-summary .el-row {
    flex-direction: column;
    gap: 16px;
  }
  
  .defect-summary .el-col {
    width: 100% !important;
  }
  
  .summary-item {
    padding: 16px;
  }
  
  .summary-icon {
    margin-right: 12px;
  }
  
  .summary-icon .el-icon {
    font-size: 24px;
  }
  
  .summary-value {
    font-size: 24px;
  }
}
  
</style>
